"""Business rules for recommendations (Module 5, ADR 0028).

A candidate asks a connection to recommend them for an open job (5A). The
endorser can read their CV, then submit a recommendation or decline. Either
side can withdraw while it's live, and an unanswered request lapses after 7
days. Other modules' data is read through their services.

    requested --submit--> submitted
        |--decline--> declined        (final for this pair and job)
        |--withdraw-> withdrawn       (either side; also from submitted)
        '--7 days---> expired         (worked out when read)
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
from app.core.rate_limit import RateLimiter
from app.core.storage import FileStorage
from app.core.uploads import FileKind
from app.modules.ai.models import AiTaskKind
from app.modules.ai.service import AiTask
from app.modules.ai.service import ask as ai_ask
from app.modules.auth.models import User
from app.modules.companies.models import Company
from app.modules.connections import service as connections
from app.modules.jobs.models import Job, JobStatus
from app.modules.jobs.schemas import CompanyBrief
from app.modules.notifications.models import NotificationType
from app.modules.notifications.service import notify
from app.modules.profiles import service as profiles

from . import repository
from .models import Endorsement, EndorsementStatus, EndorsementType, Initiator
from .schemas import (
    JobBrief,
    RecommendationDecline,
    RecommendationDraft,
    RecommendationListParams,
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
_GONE = "This request has expired"
_JOB_CLOSED = "This job is no longer open"


# --- reading ----------------------------------------------------------------


def _display_status(endorsement: Endorsement) -> str:
    return EndorsementStatus.EXPIRED if endorsement.is_expired else endorsement.status


def _job_status(job: Job) -> str:
    return "expired" if job.is_expired else job.status


def _job_open(job: Job) -> bool:
    return job.status == JobStatus.OPEN and not job.is_expired


def _read(
    endorsement: Endorsement,
    job: Job,
    company: Company,
    people: dict[uuid.UUID, connections.PersonSummary],
    me: uuid.UUID,
) -> RecommendationRead:
    """As `me` sees it. The decline reason goes only to the endorser."""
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
        recommendation=endorsement.recommendation,
        decline_reason=endorsement.decline_reason if is_endorser else None,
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


# --- asking -----------------------------------------------------------------


async def request_recommendation(
    session: AsyncSession, user: User, payload: RecommendationRequestCreate, sender: EmailSender
) -> RecommendationRead:
    """A candidate asks a connection to recommend them for an open job (5A.1-5A.2)."""
    if payload.endorser_id == user.id:
        raise UnprocessableError("You can't ask yourself for a recommendation")
    if payload.endorser_id not in await connections.people(session, {payload.endorser_id}):
        raise NotFoundError("User not found")
    if not await connections.are_connected(session, user.id, payload.endorser_id):
        raise UnprocessableError("You can only ask your connections for a recommendation")

    job = await session.get(Job, payload.job_id)
    if job is None or not _job_open(job):
        raise NotFoundError("No such open job")

    holding = await repository.get_holding_place(
        session,
        type=_TYPE,
        job_id=job.id,
        candidate_id=user.id,
        endorser_id=payload.endorser_id,
    )
    if holding is not None:
        if holding.status == EndorsementStatus.DECLINED:
            # Final for this job (ADR 0028); worded so it doesn't invite a retry.
            raise ConflictError("They can't recommend you for this job")
        if not holding.is_expired:
            raise ConflictError("You've already asked them about this job")
        # The old request lapsed: store that, so it frees the pair's place.
        holding.status = EndorsementStatus.EXPIRED
        await repository.save(session, holding)

    now = datetime.now(UTC)
    endorsement = Endorsement(
        type=_TYPE,
        initiated_by=Initiator.CANDIDATE,
        status=EndorsementStatus.REQUESTED,
        job_id=job.id,
        candidate_id=user.id,
        endorser_id=payload.endorser_id,
        request_note=payload.note or None,
        expires_at=now + REQUEST_LIFETIME,
    )
    try:
        endorsement = await repository.add(session, endorsement)
    except IntegrityError as exc:
        # The same request sent twice at once: the first one stands.
        await session.rollback()
        raise ConflictError("You've already asked them about this job") from exc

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


# --- answering --------------------------------------------------------------


def _live_request(endorsement: Endorsement) -> None:
    """The endorser can only answer a request that is still waiting."""
    if endorsement.status == EndorsementStatus.REQUESTED and endorsement.is_expired:
        raise ConflictError(_GONE)
    if endorsement.status != EndorsementStatus.REQUESTED:
        raise ConflictError("This request has already been answered")


async def _as_endorser(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID
) -> repository.Row:
    row = await _mine(session, user, endorsement_id)
    if row[0].endorser_id != user.id:
        # The candidate can see it, but only the endorser answers it.
        raise NotFoundError(_NOT_FOUND)
    return row


async def submit_recommendation(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID, payload: RecommendationSubmit
) -> RecommendationRead:
    """The endorser writes and submits the recommendation (5A.5)."""
    endorsement, job, company = await _as_endorser(session, user, endorsement_id)
    _live_request(endorsement)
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


async def decline_recommendation(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID, payload: RecommendationDecline
) -> RecommendationRead:
    """The endorser says no, with an optional private reason (5A.6)."""
    endorsement, job, company = await _as_endorser(session, user, endorsement_id)
    _live_request(endorsement)

    endorsement.decline_reason = payload.reason or None
    endorsement.status = EndorsementStatus.DECLINED
    endorsement.responded_at = datetime.now(UTC)
    await repository.save(session, endorsement)
    # The status only: the reason stays with the endorser.
    await notify(
        session,
        endorsement.candidate_id,
        NotificationType.RECOMMENDATION_DECLINED,
        f"{user.full_name} can't recommend you",
        body=_for_job(job, company),
        link=_link(endorsement),
    )
    return await get_recommendation(session, user, endorsement.id)


async def withdraw_recommendation(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID
) -> RecommendationRead:
    """Either side takes it back while it's live: still asked, or submitted
    and not yet acted on by the company (5C.5)."""
    endorsement, job, company = await _mine(session, user, endorsement_id)
    live = (
        endorsement.status == EndorsementStatus.REQUESTED and not endorsement.is_expired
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
    session: AsyncSession, user: User, endorsement_id: uuid.UUID, storage: FileStorage
) -> tuple[bytes, FileKind, str]:
    """The candidate's CV, for the endorser reviewing a waiting request (5A.4).
    Once answered, the CV is closed to them again."""
    endorsement, _, _ = await _as_endorser(session, user, endorsement_id)
    _live_request(endorsement)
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
    endorsement, job, _ = await _as_endorser(session, user, endorsement_id)
    _live_request(endorsement)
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
