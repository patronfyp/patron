"""Business rules for recommendations (Module 5, ADR 0028).

Two ways in. A candidate asks a connection to recommend them for an open
job (5A); the endorser can read their CV, then submit or decline. Or someone
recommends a connection unasked (5B); it reaches the company only if the
candidate agrees. Either side can withdraw while it's live, and anything left
waiting lapses after 7 days. Other modules' data is read through their
services.

    5A: requested --submit (endorser)-------> submitted
    5B: awaiting_consent --accept (candidate)--> submitted
    while waiting: --decline (who it waits on)--> declined  (final for the job)
                   --withdraw (either side)-----> withdrawn (also from submitted)
                   --7 days---------------------> expired   (worked out when read)
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.email import EmailDeliveryError, EmailSender
from app.core.email_layout import compose
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.core.llm import LLMClient
from app.core.rate_limit import CV_PDFS_PER_USER, RateLimiter
from app.core.storage import FileStorage
from app.core.uploads import FileKind
from app.modules.ai.models import AiTaskKind
from app.modules.ai.service import AiTask
from app.modules.ai.service import ask as ai_ask
from app.modules.auth.models import User
from app.modules.companies.models import Company
from app.modules.connections import service as connections
from app.modules.cvs import repository as cvs_repository
from app.modules.jobs.models import Job, JobStatus
from app.modules.jobs.schemas import CompanyBrief
from app.modules.notifications.models import NotificationType
from app.modules.notifications.service import notify
from app.modules.profiles import service as profiles

from . import repository
from .models import WAITING, Endorsement, EndorsementStatus, EndorsementType, Initiator
from .schemas import (
    CompanyRecommendation,
    CompanyRecommendationPage,
    JobBrief,
    ReceivedRecommendation,
    RecommendationDecline,
    RecommendationDraft,
    RecommendationListParams,
    RecommendationOffer,
    RecommendationPage,
    RecommendationRead,
    RecommendationRequestCreate,
    RecommendationSubmit,
)

logger = logging.getLogger(__name__)

# An unanswered request lapses after this long (5A.7).
REQUEST_LIFETIME = timedelta(days=7)

_TYPE = EndorsementType.RECOMMENDATION
_NOT_FOUND = "Recommendation not found"
_GONE = "This has expired"
_JOB_CLOSED = "This job is no longer open"


# --- reading ----------------------------------------------------------------


def _display_status(endorsement: Endorsement) -> str:
    return EndorsementStatus.EXPIRED if endorsement.is_expired else endorsement.status


def _job_status(job: Job) -> str:
    return "expired" if job.is_expired else job.status


def _job_open(job: Job) -> bool:
    return job.status == JobStatus.OPEN and not job.is_expired


def _answerer(endorsement: Endorsement) -> uuid.UUID:
    """Who a waiting endorsement waits on: the endorser for a request (5A),
    the candidate for consent (5B). They alone can decline it."""
    if endorsement.initiated_by == Initiator.CANDIDATE:
        return endorsement.endorser_id
    return endorsement.candidate_id


def _read(
    endorsement: Endorsement,
    job: Job,
    company: Company,
    people: dict[uuid.UUID, connections.PersonSummary],
    me: uuid.UUID,
) -> RecommendationRead:
    """As `me` sees it. A decline's reason goes only to whoever declined."""
    is_endorser = endorsement.endorser_id == me
    return RecommendationRead(
        id=endorsement.id,
        initiated_by=endorsement.initiated_by,
        status=_display_status(endorsement),
        my_side="endorser" if is_endorser else "candidate",
        job=JobBrief(
            id=job.id,
            title=job.title,
            status=_job_status(job),
            company=CompanyBrief.model_validate(company),
        ),
        candidate=people[endorsement.candidate_id],
        endorser=people[endorsement.endorser_id],
        request_note=endorsement.request_note,
        has_builder_cv=endorsement.cv_id is not None,
        recommendation=endorsement.recommendation,
        decline_reason=endorsement.decline_reason if _answerer(endorsement) == me else None,
        withdrawn_by_me=endorsement.withdrawn_by == me,
        expires_at=endorsement.expires_at,
        responded_at=endorsement.responded_at,
        created_at=endorsement.created_at,
    )


async def _read_one(
    session: AsyncSession, row: repository.Row, me: uuid.UUID
) -> RecommendationRead:
    endorsement, job, company = row
    people = await connections.people(session, {endorsement.candidate_id, endorsement.endorser_id})
    if endorsement.candidate_id not in people or endorsement.endorser_id not in people:
        # One side deactivated their account: it's no longer shown.
        raise NotFoundError(_NOT_FOUND)
    return _read(endorsement, job, company, people, me)


async def _mine(session: AsyncSession, user: User, endorsement_id: uuid.UUID) -> repository.Row:
    """A recommendation the user is part of; 404 for anyone else, so its
    existence isn't shown."""
    row = await repository.get(session, endorsement_id)
    if (
        row is None
        or row[0].type != _TYPE
        or user.id
        not in (
            row[0].candidate_id,
            row[0].endorser_id,
        )
    ):
        raise NotFoundError(_NOT_FOUND)
    return row


async def list_recommendations(
    session: AsyncSession, user: User, params: RecommendationListParams
) -> RecommendationPage:
    """My recommendations on one side, newest first. Three queries a page."""
    rows, total = await repository.list_for(
        session,
        user.id,
        side=params.side,
        type=_TYPE,
        status=params.status,
        now=datetime.now(UTC),
        limit=params.limit,
        offset=params.offset,
    )
    ids = {e.candidate_id for e, _, _ in rows} | {e.endorser_id for e, _, _ in rows}
    people = await connections.people(session, ids)
    items = [
        _read(e, job, company, people, user.id)
        for e, job, company in rows
        # A deactivated person's recommendations drop out of the list.
        if e.candidate_id in people and e.endorser_id in people
    ]
    return RecommendationPage(items=items, total=total)


async def get_recommendation(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID
) -> RecommendationRead:
    return await _read_one(session, await _mine(session, user, endorsement_id), user.id)


# --- notices ----------------------------------------------------------------


def _link(endorsement: Endorsement) -> str:
    """Where a notice opens: the recommendation's page in the app."""
    return f"/recommendations/{endorsement.id}"


def _for_job(job: Job, company: Company) -> str:
    return f"For {job.title} at {company.name}"


async def _email_request(
    sender: EmailSender, endorser: User, candidate: User, job: Job, company: Company, link: str
) -> None:
    """Tell the endorser by email too (5A.3). A failed email never undoes the
    request: the in-app notice is already there."""
    message = compose(
        subject=f"{candidate.full_name} asked you for a recommendation",
        heading=f"{candidate.full_name} asked you for a recommendation",
        lines=[
            f"They'd like you to recommend them for {job.title} at {company.name}.",
            "You can read their profile and CV, then write a recommendation or decline. "
            f"The request expires in {REQUEST_LIFETIME.days} days.",
        ],
        button=("See the request", f"{get_settings().frontend_url}{link}"),
        footer="You're getting this because you're connected on PATRON.",
    )
    try:
        await sender.send(
            to=endorser.email, subject=message.subject, body=message.text, html=message.html
        )
    except EmailDeliveryError:
        logger.warning("Recommendation request email not sent", extra={"link": link})


async def _email_offer(
    sender: EmailSender, candidate: User, endorser: User, job: Job, company: Company, link: str
) -> None:
    """Tell the candidate by email too: nothing moves without their OK (5B.3)."""
    message = compose(
        subject=f"{endorser.full_name} recommended you for {job.title}",
        heading=f"{endorser.full_name} recommended you",
        lines=[
            f"They wrote a recommendation for you for {job.title} at {company.name}.",
            "It reaches the company only if you agree. Read it, then accept or decline. "
            f"It expires in {REQUEST_LIFETIME.days} days.",
        ],
        button=("See the recommendation", f"{get_settings().frontend_url}{link}"),
        footer="You're getting this because you're connected on PATRON.",
    )
    try:
        await sender.send(
            to=candidate.email, subject=message.subject, body=message.text, html=message.html
        )
    except EmailDeliveryError:
        logger.warning("Recommendation consent email not sent", extra={"link": link})


# --- starting one -------------------------------------------------------------


def _taken(holding: Endorsement, *, asking: bool) -> str:
    """Why the pair's place is taken, pointing at what to do instead."""
    if holding.status == EndorsementStatus.REQUESTED:
        return (
            "You've already asked them about this job"
            if asking
            else "They've already asked you about this job: answer their request instead"
        )
    if holding.status == EndorsementStatus.AWAITING_CONSENT:
        return (
            "They've already recommended you for this job: answer it instead"
            if asking
            else "You've already recommended them for this job"
        )
    return "There's already a recommendation between you for this job"


async def _open_place(
    session: AsyncSession,
    me: User,
    *,
    job_id: uuid.UUID,
    candidate_id: uuid.UUID,
    endorser_id: uuid.UUID,
) -> Job:
    """The checks both ways in share: the other person is an active
    connection, the job is open, and the pair's one place for this job is
    free (5C.4). A lapsed holder is marked expired, which frees it."""
    asking = me.id == candidate_id
    other_id = endorser_id if asking else candidate_id
    if other_id == me.id:
        raise UnprocessableError(
            "You can't ask yourself for a recommendation"
            if asking
            else "You can't recommend yourself"
        )
    if other_id not in await connections.people(session, {other_id}):
        raise NotFoundError("User not found")
    if not await connections.are_connected(session, me.id, other_id):
        raise UnprocessableError(
            "You can only ask your connections for a recommendation"
            if asking
            else "You can only recommend your connections"
        )

    job = await session.get(Job, job_id)
    if job is None or not _job_open(job):
        raise NotFoundError("No such open job")

    holding = await repository.get_holding_place(
        session, type=_TYPE, job_id=job.id, candidate_id=candidate_id, endorser_id=endorser_id
    )
    if holding is None:
        return job
    if holding.status == EndorsementStatus.DECLINED:
        # Final for this pair and job (ADR 0028), whoever said no; worded so
        # it doesn't invite a retry.
        raise ConflictError(
            "They can't recommend you for this job"
            if asking
            else "You can't recommend them for this job"
        )
    if not holding.is_expired:
        raise ConflictError(_taken(holding, asking=asking))
    # The old one lapsed: store that, so it frees the pair's place.
    holding.status = EndorsementStatus.EXPIRED
    await repository.save(session, holding)
    return job


async def _add(session: AsyncSession, endorsement: Endorsement, *, asking: bool) -> Endorsement:
    try:
        return await repository.add(session, endorsement)
    except IntegrityError as exc:
        # The same one sent twice at once: the first stands.
        await session.rollback()
        raise ConflictError(
            "You've already asked them about this job"
            if asking
            else "You've already recommended them for this job"
        ) from exc


async def request_recommendation(
    session: AsyncSession, user: User, payload: RecommendationRequestCreate, sender: EmailSender
) -> RecommendationRead:
    """A candidate asks a connection to recommend them for an open job (5A.1-5A.2),
    optionally with one of their CV Builder CVs for the endorser to read (#170)."""
    if payload.cv_id is not None and not await cvs_repository.get_for_user(
        session, user.id, payload.cv_id
    ):
        raise UnprocessableError("Choose one of your own CVs.")
    job = await _open_place(
        session, user, job_id=payload.job_id, candidate_id=user.id, endorser_id=payload.endorser_id
    )
    endorsement = await _add(
        session,
        Endorsement(
            type=_TYPE,
            initiated_by=Initiator.CANDIDATE,
            status=EndorsementStatus.REQUESTED,
            job_id=job.id,
            candidate_id=user.id,
            endorser_id=payload.endorser_id,
            request_note=payload.note or None,
            cv_id=payload.cv_id,
            expires_at=datetime.now(UTC) + REQUEST_LIFETIME,
        ),
        asking=True,
    )

    company = await session.get(Company, job.company_id)
    endorser = await session.get(User, endorsement.endorser_id)
    link = _link(endorsement)
    await notify(
        session,
        endorsement.endorser_id,
        NotificationType.RECOMMENDATION_REQUESTED,
        f"{user.full_name} asked you for a recommendation",
        body=_for_job(job, company),
        link=link,
    )
    await _email_request(sender, endorser, user, job, company, link)
    return await get_recommendation(session, user, endorsement.id)


async def recommend_someone(
    session: AsyncSession, user: User, payload: RecommendationOffer, sender: EmailSender
) -> RecommendationRead:
    """Recommend a connection for an open job, unasked (5B.1-5B.3). It waits
    for their consent and reaches the company only if they agree (5B.4)."""
    job = await _open_place(
        session, user, job_id=payload.job_id, candidate_id=payload.candidate_id, endorser_id=user.id
    )
    endorsement = await _add(
        session,
        Endorsement(
            type=_TYPE,
            initiated_by=Initiator.ENDORSER,
            status=EndorsementStatus.AWAITING_CONSENT,
            job_id=job.id,
            candidate_id=payload.candidate_id,
            endorser_id=user.id,
            recommendation=payload.recommendation,
            expires_at=datetime.now(UTC) + REQUEST_LIFETIME,
        ),
        asking=False,
    )

    company = await session.get(Company, job.company_id)
    candidate = await session.get(User, endorsement.candidate_id)
    link = _link(endorsement)
    await notify(
        session,
        endorsement.candidate_id,
        NotificationType.RECOMMENDATION_OFFERED,
        f"{user.full_name} recommended you",
        body=f"{_for_job(job, company)}. It needs your OK before it's sent.",
        link=link,
    )
    await _email_offer(sender, candidate, user, job, company, link)
    return await get_recommendation(session, user, endorsement.id)


# --- answering --------------------------------------------------------------


def _waiting(endorsement: Endorsement, status: EndorsementStatus) -> None:
    """It must still be waiting in `status` to be answered."""
    if endorsement.status == status and endorsement.is_expired:
        raise ConflictError(_GONE)
    if endorsement.status != status:
        raise ConflictError("This has already been answered")


async def _as(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID, side: str
) -> repository.Row:
    """One the user is on `side` of. The other side can see it, but gets a
    404 for acting as this side, as an outsider would."""
    row = await _mine(session, user, endorsement_id)
    mine = row[0].endorser_id if side == "endorser" else row[0].candidate_id
    if mine != user.id:
        raise NotFoundError(_NOT_FOUND)
    return row


async def submit_recommendation(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID, payload: RecommendationSubmit
) -> RecommendationRead:
    """The endorser writes and submits a requested recommendation (5A.5)."""
    endorsement, job, company = await _as(session, user, endorsement_id, "endorser")
    _waiting(endorsement, EndorsementStatus.REQUESTED)
    if not _job_open(job):
        raise ConflictError(_JOB_CLOSED)

    endorsement.recommendation = payload.recommendation
    endorsement.status = EndorsementStatus.SUBMITTED
    endorsement.responded_at = datetime.now(UTC)
    await repository.save(session, endorsement)
    await notify(
        session,
        endorsement.candidate_id,
        NotificationType.RECOMMENDATION_SUBMITTED,
        f"{user.full_name} recommended you",
        body=_for_job(job, company),
        link=_link(endorsement),
    )
    return await get_recommendation(session, user, endorsement.id)


async def accept_recommendation(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID
) -> RecommendationRead:
    """The candidate agrees to be put forward; it goes to the company (5B.4, 5B.5)."""
    endorsement, job, company = await _as(session, user, endorsement_id, "candidate")
    _waiting(endorsement, EndorsementStatus.AWAITING_CONSENT)
    if not _job_open(job):
        raise ConflictError(_JOB_CLOSED)

    endorsement.status = EndorsementStatus.SUBMITTED
    endorsement.responded_at = datetime.now(UTC)
    await repository.save(session, endorsement)
    await notify(
        session,
        endorsement.endorser_id,
        NotificationType.RECOMMENDATION_ACCEPTED,
        f"{user.full_name} agreed to your recommendation",
        body=f"{_for_job(job, company)}. It's been sent to the company.",
        link=_link(endorsement),
    )
    return await get_recommendation(session, user, endorsement.id)


async def decline_recommendation(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID, payload: RecommendationDecline
) -> RecommendationRead:
    """Whoever it waits on says no, with an optional reason only they see:
    the endorser to a request (5A.6), or the candidate to being put forward
    (5B.4). Final for this pair and job."""
    endorsement, job, company = await _mine(session, user, endorsement_id)
    if _answerer(endorsement) != user.id:
        raise NotFoundError(_NOT_FOUND)
    asked = endorsement.initiated_by == Initiator.CANDIDATE
    _waiting(
        endorsement,
        EndorsementStatus.REQUESTED if asked else EndorsementStatus.AWAITING_CONSENT,
    )

    endorsement.decline_reason = payload.reason or None
    endorsement.status = EndorsementStatus.DECLINED
    endorsement.responded_at = datetime.now(UTC)
    await repository.save(session, endorsement)
    # The status only: the reason stays with whoever declined.
    await notify(
        session,
        endorsement.candidate_id if asked else endorsement.endorser_id,
        NotificationType.RECOMMENDATION_DECLINED,
        f"{user.full_name} can't recommend you"
        if asked
        else f"{user.full_name} declined your recommendation",
        body=_for_job(job, company),
        link=_link(endorsement),
    )
    return await get_recommendation(session, user, endorsement.id)


async def withdraw_recommendation(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID
) -> RecommendationRead:
    """Either side takes it back while it's live: still waiting (asked, or
    for consent), or submitted and not yet acted on by the company (5C.5)."""
    endorsement, job, company = await _mine(session, user, endorsement_id)
    live = (
        endorsement.status in WAITING and not endorsement.is_expired
    ) or endorsement.status == EndorsementStatus.SUBMITTED
    if not live:
        raise ConflictError("Only a live recommendation can be withdrawn")

    endorsement.status = EndorsementStatus.WITHDRAWN
    endorsement.withdrawn_by = user.id
    await repository.save(session, endorsement)
    other = (
        endorsement.endorser_id if user.id == endorsement.candidate_id else endorsement.candidate_id
    )
    await notify(
        session,
        other,
        NotificationType.RECOMMENDATION_WITHDRAWN,
        f"{user.full_name} withdrew a recommendation",
        body=_for_job(job, company),
        link=_link(endorsement),
    )
    return await get_recommendation(session, user, endorsement.id)


async def read_candidate_cv(
    session: AsyncSession,
    user: User,
    endorsement_id: uuid.UUID,
    storage: FileStorage,
    limiter: RateLimiter,
) -> tuple[bytes, FileKind, str]:
    """The candidate's CV, for the endorser reviewing a waiting request (5A.4).
    Once answered, the CV is closed to them again. The CV Builder CV the
    candidate chose (#170), rendered now, else their uploaded CV."""
    endorsement, _, _ = await _as(session, user, endorsement_id, "endorser")
    _waiting(endorsement, EndorsementStatus.REQUESTED)
    if endorsement.cv_id is not None:
        # Imported here: the CV module shows recommendations, so it imports this one.
        from app.modules.cvs import service as cvs

        await limiter.hit(CV_PDFS_PER_USER, str(user.id))
        file_name, pdf = await cvs.pdf_of(session, endorsement.candidate_id, endorsement.cv_id)
        return pdf, FileKind.PDF, file_name
    return await profiles.read_cv_for(session, endorsement.candidate_id, storage)


# --- "Draft with AI" (#146, Module 10.3) ------------------------------------

_DRAFT_TASK = AiTask(
    kind=AiTaskKind.RECOMMENDATION_DRAFT,
    instructions=(
        "You help someone write a recommendation for a candidate applying to "
        "a job. Given the candidate's headline, bio and skills, and the job's "
        "title and requirements, write a short, specific, first-person draft "
        "recommendation (as if the recommender wrote it) connecting the "
        "candidate's background to what the role needs. Do not invent facts "
        "not given, invent a working relationship, or mention anything about "
        "contacting the candidate. "
        'Reply as JSON: {"recommendation": "..."}.'
    ),
    output=RecommendationDraft,
)


async def draft_recommendation(
    session: AsyncSession,
    user: User,
    llm: LLMClient,
    limiter: RateLimiter,
    endorsement_id: uuid.UUID,
) -> RecommendationDraft:
    """A draft from the candidate's profile and the job's requirements - no
    contact details go in. The endorser edits it before submitting."""
    endorsement, job, _ = await _as(session, user, endorsement_id, "endorser")
    _waiting(endorsement, EndorsementStatus.REQUESTED)
    if not _job_open(job):
        raise ConflictError(_JOB_CLOSED)
    candidate = await profiles.get_public_profile(session, endorsement.candidate_id)
    data = {
        "candidate": {
            "headline": candidate.headline,
            "bio": candidate.bio,
            "skills": candidate.skills,
            "job_title": candidate.job_title,
        },
        "job": {"title": job.title, "requirements": job.requirements},
    }
    return await ai_ask(session, llm, limiter, user.id, _DRAFT_TASK, data)


# --- what a company sees (#147, Module 5C.1) -----------------------------------


async def submitted_counts(session: AsyncSession, job_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """How many recommendations each job has received: submitted ones only."""
    return await repository.submitted_counts(session, job_ids, type=_TYPE)


async def list_for_job(
    session: AsyncSession, job_id: uuid.UUID, *, limit: int, offset: int
) -> CompanyRecommendationPage:
    """The submitted recommendations for one job, newest first. The caller has
    already checked the user may see this company's job. Three queries a page:
    the count, the rows, and the people with how each pair knows each other."""
    rows, total = await repository.list_submitted_for_job(
        session, job_id, type=_TYPE, limit=limit, offset=offset
    )
    ids = {e.candidate_id for e in rows} | {e.endorser_id for e in rows}
    people = await connections.people(session, ids)
    types = await connections.pair_types(session, [(e.endorser_id, e.candidate_id) for e in rows])
    items = [
        CompanyRecommendation(
            id=e.id,
            recommender=people[e.endorser_id],
            candidate=people[e.candidate_id],
            relationship=types[(e.endorser_id, e.candidate_id)],
            recommendation=e.recommendation or "",
            submitted_at=e.responded_at or e.created_at,
        )
        for e in rows
        # A deactivated person's recommendations drop out, as in the other lists.
        if e.candidate_id in people and e.endorser_id in people
    ]
    return CompanyRecommendationPage(items=items, total=total)


async def submitted_about(
    session: AsyncSession, candidate_id: uuid.UUID, ids: list[uuid.UUID]
) -> list[ReceivedRecommendation]:
    """The recommendations a candidate chose to show on their CV, in the order
    they chose. Only submitted ones about this candidate are ever returned, so a
    withdrawn one, or anyone else's, drops out without the CV being edited
    (ADR 0030, decision 7). Three queries at most: the rows, the people, and
    how each pair knows each other."""
    rows = {
        e.id: e
        for e in await repository.list_submitted_about(session, candidate_id, ids, type=_TYPE)
    }
    if not rows:
        return []
    people = await connections.people(
        session, {e.endorser_id for e in rows.values()} | {candidate_id}
    )
    types = await connections.pair_types(
        session, [(e.endorser_id, candidate_id) for e in rows.values()]
    )
    return [
        ReceivedRecommendation(
            id=e.id,
            recommender=people[e.endorser_id],
            relationship=types[(e.endorser_id, candidate_id)],
            recommendation=e.recommendation or "",
            submitted_at=e.responded_at or e.created_at,
        )
        for e in (rows[i] for i in dict.fromkeys(ids) if i in rows)
        # A deactivated recommender drops out, as in the other lists.
        if e.endorser_id in people
    ]
