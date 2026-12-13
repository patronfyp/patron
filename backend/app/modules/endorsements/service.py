"""Business rules for recommendations (Module 5, ADR 0028) and employee
referrals (Module 6, ADR 0032). The two share this flow: a `Kind` says which,
and a referral adds who may give one, a monthly limit, a reference code and a
bonus flag.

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
import secrets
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
from app.core.redaction import redact
from app.core.storage import FileStorage
from app.core.uploads import FileKind
from app.modules.ai.models import AiTaskKind
from app.modules.ai.service import AiTask
from app.modules.ai.service import ask as ai_ask
from app.modules.auth import repository as auth_repository
from app.modules.auth.models import User
from app.modules.companies import repository as companies_repository
from app.modules.companies.models import Company
from app.modules.connections import service as connections
from app.modules.cvs import repository as cvs_repository
from app.modules.jobs import repository as jobs_repository
from app.modules.jobs.models import Job, JobStatus
from app.modules.jobs.schemas import CompanyBrief
from app.modules.notifications.service import notify
from app.modules.profiles import service as profiles
from app.modules.verification import repository as verification_repository
from app.modules.verification.models import VerificationKind

from . import fit, repository
from .kinds import RECOMMENDATION, REFERRAL, Kind
from .models import (
    WAITING,
    CompanyStatus,
    Endorsement,
    EndorsementStatus,
    EndorsementType,
    Initiator,
)
from .schemas import (
    CompanyRecommendation,
    CompanyRecommendationPage,
    JobBrief,
    OpenTo,
    ProfileRecommendation,
    ProfileTrust,
    ReceivedRecommendation,
    RecommendationDecline,
    RecommendationDraft,
    RecommendationListParams,
    RecommendationOffer,
    RecommendationPage,
    RecommendationRead,
    RecommendationRequestCreate,
    RecommendationSubmit,
    RecommenderReason,
    RecommenderReasons,
    RecommenderReasonsDraft,
    RecommenderSuggestion,
    RecommenderSuggestionPage,
    ReferralOptions,
    Referrer,
    RequestNoteDraft,
    RequestNoteDraftRequest,
)

logger = logging.getLogger(__name__)

# An unanswered request lapses after this long (5A.7).
REQUEST_LIFETIME = timedelta(days=7)

# A CV shows recommendations only; a company sees both kinds.
_TYPE = RECOMMENDATION.type
_KINDS = {kind.type: kind for kind in (RECOMMENDATION, REFERRAL)}
_ANSWERS = {
    CompanyStatus.REVIEWED: "reviewed",
    CompanyStatus.SHORTLISTED: "shortlisted",
    CompanyStatus.REJECTED: "didn't take forward",
}
_GONE = "This has expired"
_JOB_CLOSED = "This job is no longer open"
# What a referrer may write in a month if they have no profile settings yet.
DEFAULT_MONTHLY_LIMIT = 5
_MAX_REFERRERS = 50
# Letters and digits that can't be mistaken for each other when read out.
_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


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
        reference_code=endorsement.reference_code,
        company_status=endorsement.company_status,
        bonus_eligible=endorsement.bonus_eligible,
    )


async def _read_one(
    session: AsyncSession, row: repository.Row, me: uuid.UUID
) -> RecommendationRead:
    endorsement, job, company = row
    kind = REFERRAL if endorsement.type == REFERRAL.type else RECOMMENDATION
    people = await connections.people(session, {endorsement.candidate_id, endorsement.endorser_id})
    if endorsement.candidate_id not in people or endorsement.endorser_id not in people:
        # One side deactivated their account: it's no longer shown.
        raise NotFoundError(kind.not_found)
    return _read(endorsement, job, company, people, me)


async def _mine(
    session: AsyncSession,
    user: User,
    endorsement_id: uuid.UUID,
    kind: Kind,
) -> repository.Row:
    """One of this kind that the user is part of; 404 for anyone else, so its
    existence isn't shown. A referral is not reachable as a recommendation."""
    row = await repository.get(session, endorsement_id)
    if (
        row is None
        or row[0].type != kind.type
        or user.id
        not in (
            row[0].candidate_id,
            row[0].endorser_id,
        )
    ):
        raise NotFoundError(kind.not_found)
    return row


async def list_recommendations(
    session: AsyncSession,
    user: User,
    params: RecommendationListParams,
    kind: Kind = RECOMMENDATION,
) -> RecommendationPage:
    """Mine of one kind on one side, newest first. Three queries a page."""
    rows, total = await repository.list_for(
        session,
        user.id,
        side=params.side,
        type=kind.type,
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
    session: AsyncSession,
    user: User,
    endorsement_id: uuid.UUID,
    kind: Kind = RECOMMENDATION,
) -> RecommendationRead:
    return await _read_one(session, await _mine(session, user, endorsement_id, kind), user.id)


# --- notices ----------------------------------------------------------------


def _link(endorsement: Endorsement, kind: Kind) -> str:
    """Where a notice opens: its page in the app."""
    return f"/{kind.path}/{endorsement.id}"


def _for_job(job: Job, company: Company) -> str:
    return f"For {job.title} at {company.name}"


async def _email_request(
    sender: EmailSender,
    endorser: User,
    candidate: User,
    job: Job,
    company: Company,
    link: str,
    kind: Kind,
) -> None:
    """Tell the endorser by email too (5A.3). A failed email never undoes the
    request: the in-app notice is already there."""
    message = compose(
        subject=f"{candidate.full_name} asked you for a {kind.noun}",
        heading=f"{candidate.full_name} asked you for a {kind.noun}",
        lines=[
            f"They'd like you to {kind.verb} them for {job.title} at {company.name}.",
            f"You can read their profile and CV, then write a {kind.noun} or decline. "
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
        logger.warning("Endorsement request email not sent", extra={"link": link})


async def _email_offer(
    sender: EmailSender,
    candidate: User,
    endorser: User,
    job: Job,
    company: Company,
    link: str,
    kind: Kind,
) -> None:
    """Tell the candidate by email too: nothing moves without their OK (5B.3)."""
    message = compose(
        subject=f"{endorser.full_name} {kind.past} you for {job.title}",
        heading=f"{endorser.full_name} {kind.past} you",
        lines=[
            f"They wrote a {kind.noun} for you for {job.title} at {company.name}.",
            "It reaches the company only if you agree. Read it, then accept or decline. "
            f"It expires in {REQUEST_LIFETIME.days} days.",
        ],
        button=(f"See the {kind.noun}", f"{get_settings().frontend_url}{link}"),
        footer="You're getting this because you're connected on PATRON.",
    )
    try:
        await sender.send(
            to=candidate.email, subject=message.subject, body=message.text, html=message.html
        )
    except EmailDeliveryError:
        logger.warning("Endorsement consent email not sent", extra={"link": link})


# --- who may refer (ADR 0032) -------------------------------------------------


def _on_domain(email: str, domain: str) -> bool:
    email_domain = email.rsplit("@", 1)[1]
    return email_domain == domain or email_domain.endswith("." + domain)


async def _works_at(session: AsyncSession, user_id: uuid.UUID, company: Company) -> bool:
    """A confirmed work email on the company's domain. An uploaded employment
    letter is not enough: nobody reviews letters yet."""
    emails = await verification_repository.list_verified_emails(
        session, user_id, VerificationKind.EMPLOYER
    )
    return any(_on_domain(email, company.domain) for email in emails)


async def _check_can_refer(
    session: AsyncSession, endorser_id: uuid.UUID, company: Company, *, asking: bool
) -> None:
    """Checked when a referral starts and again when it is written: jobs
    change, and so do employers."""
    if not company.employees_can_refer:
        raise UnprocessableError(f"{company.name} doesn't take employee referrals")
    if not await _works_at(session, endorser_id, company):
        raise UnprocessableError(
            f"They haven't verified a {company.name} work email, so they can't refer you"
            if asking
            else f"Verify your {company.name} work email to refer someone there"
        )


async def _vouch(session: AsyncSession, endorsement: Endorsement) -> None:
    """The referrer puts their name to it: within their monthly limit, and with
    a reference code. The caller commits, which releases the lock."""
    endorser_id = endorsement.endorser_id
    # Two referrals written at once are counted one after the other.
    await repository.lock_user(session, endorser_id)
    profile = await profiles.get_profile(session, endorser_id)
    limit = profile.monthly_referral_limit if profile else DEFAULT_MONTHLY_LIMIT
    now = datetime.now(UTC)
    if limit is not None:
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        written = await repository.count_vouched_since(
            session, endorser_id, type=REFERRAL.type, since=month_start
        )
        if written >= limit:
            raise ConflictError(f"You've reached your limit of {limit} referrals this month")
    code = None
    while code is None or await repository.reference_code_taken(session, code):
        code = "REF-" + "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
    endorsement.vouched_at = now
    endorsement.reference_code = code


async def referral_options(session: AsyncSession, user: User, job_id: uuid.UUID) -> ReferralOptions:
    """For one open job: can I refer someone to it, and which of my connections
    can refer me (6.2, 6.3)."""
    job = await jobs_repository.get_by_id(session, job_id)
    if job is None or not _job_open(job):
        raise NotFoundError("No such open job")
    company = await companies_repository.get(session, job.company_id)
    if not company.employees_can_refer:
        return ReferralOptions(accepts_referrals=False, can_refer=False, referrers=[])
    scored = await _fit_referrers(session, user, job, company)
    return ReferralOptions(
        accepts_referrals=True,
        can_refer=await _works_at(session, user.id, company),
        referrers=[
            Referrer(
                **person.model_dump(),
                best_fit=rank < _BEST_FIT_COUNT and found.score >= _BEST_FIT_SCORE,
                reasons=found.reasons,
            )
            for rank, (person, found) in enumerate(scored)
        ],
    )


async def _fit_referrers(
    session: AsyncSession, user: User, job: Job, company: Company
) -> list[tuple[connections.PersonSummary, fit.Fit]]:
    """My connections with a verified work email at the company, best fit
    first; the same fit alphabetically (Module 10.9)."""
    ids = await repository.connections_with_work_email(
        session, user.id, company.domain, limit=_MAX_REFERRERS
    )
    people = await connections.people(session, set(ids))
    by_name = sorted(people.values(), key=lambda person: person.full_name.lower())
    return await _fit_people(session, user, job, by_name)


_REFERRER_REASONS_TASK = AiTask(
    kind=AiTaskKind.REFERRER_REASONS,
    instructions=(
        "You help a job seeker choose which of their connections to ask for an "
        "employee referral for a job. Every person works at the company that is "
        "hiring. The data has the job's title and skills, and people, each with "
        "a number n and the facts a fixed rule found about them: which of the "
        "job's skills they list, what they do, and what they share with the job "
        "seeker. For each person write one sentence of at most 140 characters, "
        "to the job seeker as 'you', saying why this person is a good one to ask "
        "to refer you for this job. Use only the facts given: never invent "
        "teams, projects, years or how well they know each other. Say 'they' for "
        "the person, never a name, and do not rank or compare people. "
        'Reply as JSON: {"reasons": [{"n": 1, "reason": "..."}]}, one entry for '
        "each person."
    ),
    output=RecommenderReasonsDraft,
)


async def explain_referrers(
    session: AsyncSession,
    user: User,
    llm: LLMClient,
    limiter: RateLimiter,
    job_id: uuid.UUID,
) -> RecommenderReasons:
    """The AI's sentence for each best-fit referrer of this job: the same as
    for recommenders (explain_recommenders), for the people who can refer me."""
    job = await session.get(Job, job_id)
    if job is None or not _job_open(job):
        raise NotFoundError("No such open job")
    company = await session.get(Company, job.company_id)
    if not company.employees_can_refer:
        return RecommenderReasons(items=[])
    scored = await _fit_referrers(session, user, job, company)
    known = ("Works at the company hiring for this job",)
    return await _explain(
        session, user, llm, limiter, job, scored, _REFERRER_REASONS_TASK, known=known
    )


# --- who to ask (Module 10.8) -------------------------------------------------

# Connections ranked, newest first; the rest of a very long list is not looked at.
_SUGGEST_POOL = 200
# The tag goes to the few best, and only when they are a real fit.
_BEST_FIT_COUNT = 3
_BEST_FIT_SCORE = 40


async def _rank_connections(
    session: AsyncSession, user: User, job_id: uuid.UUID, *, query: str | None
) -> tuple[Job, list[tuple[connections.PersonSummary, fit.Fit]]]:
    """The open job, and my connections best-fit first. Four queries however
    many connections: the people, their skills, what each shares with me, and
    the job."""
    job = await session.get(Job, job_id)
    if job is None or not _job_open(job):
        raise NotFoundError("No such open job")
    people = await connections.connected_people(session, user, query=query, limit=_SUGGEST_POOL)
    return job, await _fit_people(session, user, job, people)


async def _fit_people(
    session: AsyncSession, user: User, job: Job, people: list[connections.PersonSummary]
) -> list[tuple[connections.PersonSummary, fit.Fit]]:
    """`people` with how well each fits `job`, best first and otherwise in the
    order given. Two queries: their skills, and what each shares with me."""
    ids = [person.user_id for person in people]
    skills = await profiles.skills_of(session, ids)
    shared = await connections.shared_verifications_with(session, user.id, ids)
    scored = [
        (
            person,
            fit.fit(
                job_title=job.title,
                job_skills=job.skills,
                skills=skills.get(person.user_id, []),
                title=person.job_title,
                shared=shared.get(person.user_id, set()),
            ),
        )
        for person in people
    ]
    scored.sort(key=lambda pair: -pair[1].score)
    return scored


async def suggest_recommenders(
    session: AsyncSession,
    user: User,
    job_id: uuid.UUID,
    *,
    query: str | None,
    limit: int,
) -> RecommenderSuggestionPage:
    """My connections, ordered by how well each could recommend me for this
    open job (see fit.py)."""
    _, scored = await _rank_connections(session, user, job_id, query=query)
    items = [
        RecommenderSuggestion(
            person=person,
            score=found.score,
            best_fit=rank < _BEST_FIT_COUNT and found.score >= _BEST_FIT_SCORE,
            reasons=found.reasons,
        )
        for rank, (person, found) in enumerate(scored[:limit])
    ]
    return RecommenderSuggestionPage(items=items, total=len(scored))


_REASONS_TASK = AiTask(
    kind=AiTaskKind.RECOMMENDER_REASONS,
    instructions=(
        "You help a job seeker choose which of their connections to ask for a "
        "recommendation for a job. The data has the job's title and skills, and "
        "people, each with a number n and the facts a fixed rule found about "
        "them: which of the job's skills they list, what they do, and what they "
        "share with the job seeker. For each person write one sentence of at "
        "most 140 characters, to the job seeker as 'you', saying why this person "
        "is a good one to ask for this job. Use only the facts given: never "
        "invent employers, projects, years or how well they know each other. "
        '"Verified at the same employer" only means both have a verified work '
        "email there. Say 'they' for the person, never a name, and do not rank "
        "or compare people. "
        'Reply as JSON: {"reasons": [{"n": 1, "reason": "..."}]}, one entry for '
        "each person."
    ),
    output=RecommenderReasonsDraft,
)


def _fact_for_model(reason: str) -> str:
    """A reason as the model may see it. The rest are fixed wording and the
    job's own skills; their job title is their own text, so it stays out."""
    if reason.startswith("Works as "):
        return "Has a job title like this role's"
    return reason


async def explain_recommenders(
    session: AsyncSession,
    user: User,
    llm: LLMClient,
    limiter: RateLimiter,
    job_id: uuid.UUID,
) -> RecommenderReasons:
    """One sentence from the AI for each of the best-fit connections, in a
    single call. Only the facts the rules found go in, under a number: no name,
    email or phone. The ranking itself stays with the rules."""
    job, scored = await _rank_connections(session, user, job_id, query=None)
    return await _explain(session, user, llm, limiter, job, scored, _REASONS_TASK)


async def _explain(
    session: AsyncSession,
    user: User,
    llm: LLMClient,
    limiter: RateLimiter,
    job: Job,
    scored: list[tuple[connections.PersonSummary, fit.Fit]],
    task: AiTask[RecommenderReasonsDraft],
    *,
    known: tuple[str, ...] = (),
) -> RecommenderReasons:
    """The AI's sentence for each best-fit person in `scored`. `known` are facts
    true of every one of them, added to what the rules found."""
    best = [
        (person, found)
        for person, found in scored[:_BEST_FIT_COUNT]
        if found.score >= _BEST_FIT_SCORE
    ]
    if not best:
        return RecommenderReasons(items=[])
    data = {
        "job": {"title": job.title, "skills": job.skills},
        "people": [
            {"n": number, "facts": [*known, *(_fact_for_model(fact) for fact in found.reasons)]}
            for number, (_, found) in enumerate(best, start=1)
        ],
    }
    answer = await ai_ask(session, llm, limiter, user.id, task, data)
    said = {
        line.n: line.reason[0].upper() + line.reason[1:] for line in answer.reasons if line.reason
    }
    return RecommenderReasons(
        items=[
            RecommenderReason(user_id=person.user_id, reason=said[number])
            for number, (person, _) in enumerate(best, start=1)
            if number in said
        ]
    )


# --- what a profile shows (#260 to #263) --------------------------------------

_PROFILE_LIMIT = 20


async def profile_trust(session: AsyncSession, viewer: User, user_id: uuid.UUID) -> ProfileTrust:
    """Counts, the recommendations the person chose to show, what they are open
    to and what the viewer has in common with them. Your own profile lists every
    submitted recommendation, so you can turn each on or off."""
    person = await auth_repository.get_by_id(session, user_id)
    if person is None or not person.is_active:
        raise NotFoundError("Profile not found")
    own = user_id == viewer.id
    counts = await repository.count_submitted_about(session, user_id)

    rows = await repository.list_for_profile(
        session, user_id, type=_TYPE, only_shown=not own, limit=_PROFILE_LIMIT
    )
    ids = {e.endorser_id for e, _, _ in rows}
    people = await connections.people(session, ids) if ids else {}
    types = await connections.pair_types(session, [(i, user_id) for i in ids]) if ids else {}
    shown = [
        ProfileRecommendation(
            id=e.id,
            recommender=people[e.endorser_id],
            relationship=types[(e.endorser_id, user_id)],
            recommendation=e.recommendation or "",
            job_title=job.title,
            company_name=company.name,
            shown=e.show_on_profile,
        )
        for e, job, company in rows
    ]

    shared = set() if own else await connections.shared_verifications(session, viewer.id, user_id)
    return ProfileTrust(
        recommendations=counts.get(_TYPE, 0),
        referrals=counts.get(EndorsementType.EMPLOYEE_REFERRAL, 0),
        connections=await connections.count_of(session, user_id),
        shown=shown,
        open_to=await _open_to(session, user_id, shared),
        in_common=sorted(shared),
    )


async def _open_to(
    session: AsyncSession, user_id: uuid.UUID, shared: set[VerificationKind]
) -> OpenTo | None:
    """What they are looking for. Hidden when they asked not to be found, and
    from anyone at their current employer - onboarding promises that."""
    profile = await profiles.get_profile(session, user_id)
    if profile is None or not profile.open_to_referrers:
        return None
    if VerificationKind.EMPLOYER in shared:
        return None
    if not (profile.desired_roles or profile.work_mode or profile.preferred_locations):
        return None
    return OpenTo(
        desired_roles=profile.desired_roles,
        work_mode=profile.work_mode,
        preferred_locations=profile.preferred_locations,
        available_from=profile.available_from,
    )


async def show_on_profile(
    session: AsyncSession, user: User, endorsement_id: uuid.UUID, show: bool
) -> None:
    """The person a recommendation is about puts it on their profile, or takes it
    off. Only a submitted one can be shown."""
    endorsement, _, _ = await _as(session, user, endorsement_id, "candidate", RECOMMENDATION)
    if show and endorsement.status != EndorsementStatus.SUBMITTED:
        raise ConflictError("Only a submitted recommendation can be shown.")
    endorsement.show_on_profile = show
    await repository.save(session, endorsement)


# --- the note sent with a request ---------------------------------------------

_NOTE_TASK = AiTask(
    kind=AiTaskKind.REQUEST_NOTE,
    instructions=(
        "You help a job seeker write the short note sent with a request to a "
        "connection: asking them to recommend or refer the job seeker for one job. "
        "The data has what is being asked, the job, matched_skills (skills the job "
        "asks for that the job seeker lists) and the job seeker's profile. Write two "
        "or three sentences, under 350 characters, in the first person: say which "
        "role and ask plainly, give one concrete thing from the profile that makes "
        "you a fit, and make it easy to say no. No greeting, no name, no sign-off, "
        "no flattery, and never claim you have worked or studied together. Use only "
        "facts in the data. "
        'Reply as JSON: {"note": "..."}.'
    ),
    output=RequestNoteDraft,
)


async def draft_request_note(
    session: AsyncSession,
    user: User,
    llm: LLMClient,
    limiter: RateLimiter,
    payload: RequestNoteDraftRequest,
    kind: Kind = RECOMMENDATION,
) -> RequestNoteDraft:
    """A note for a request the user is allowed to make: the same checks as
    making it. Nothing is created or sent, and no names reach the model."""
    job = await _open_place(
        session,
        user,
        kind,
        job_id=payload.job_id,
        candidate_id=user.id,
        endorser_id=payload.endorser_id,
    )
    profile = await profiles.get_profile(session, user.id)
    skills = profile.skills if profile else []
    listed = {skill.lower() for skill in skills}

    def safe(text: str | None) -> str | None:
        return redact(text, user.full_name) if text else None

    data = {
        "asking_for": kind.noun,
        "job": {"title": job.title, "skills": job.skills},
        "matched_skills": [skill for skill in job.skills if skill.lower() in listed],
        "profile": {
            "headline": safe(profile.headline if profile else None),
            "bio": safe(profile.bio if profile else None),
            "skills": skills,
        },
    }
    return await ai_ask(session, llm, limiter, user.id, _NOTE_TASK, data)


# --- starting one -------------------------------------------------------------


def _taken(holding: Endorsement, kind: Kind, *, asking: bool) -> str:
    """Why the pair's place is taken, pointing at what to do instead."""
    if holding.status == EndorsementStatus.REQUESTED:
        return (
            "You've already asked them about this job"
            if asking
            else "They've already asked you about this job: answer their request instead"
        )
    if holding.status == EndorsementStatus.AWAITING_CONSENT:
        return (
            f"They've already {kind.past} you for this job: answer it instead"
            if asking
            else f"You've already {kind.past} them for this job"
        )
    return f"There's already a {kind.noun} between you for this job"


async def _open_place(
    session: AsyncSession,
    me: User,
    kind: Kind,
    *,
    job_id: uuid.UUID,
    candidate_id: uuid.UUID,
    endorser_id: uuid.UUID,
) -> Job:
    """The checks both ways in share: the other person is an active
    connection, the job is open, the endorser may give this kind, and the
    pair's one place for this job is free (5C.4). A lapsed holder is marked
    expired, which frees it."""
    asking = me.id == candidate_id
    other_id = endorser_id if asking else candidate_id
    if other_id == me.id:
        raise UnprocessableError(
            f"You can't ask yourself for a {kind.noun}"
            if asking
            else f"You can't {kind.verb} yourself"
        )
    if other_id not in await connections.people(session, {other_id}):
        raise NotFoundError("User not found")
    if not await connections.are_connected(session, me.id, other_id):
        raise UnprocessableError(
            f"You can only ask your connections for a {kind.noun}"
            if asking
            else f"You can only {kind.verb} your connections"
        )

    job = await jobs_repository.get_by_id(session, job_id)
    if job is None or not _job_open(job):
        raise NotFoundError("No such open job")
    if kind is REFERRAL:
        company = await companies_repository.get(session, job.company_id)
        await _check_can_refer(session, endorser_id, company, asking=asking)

    holding = await repository.get_holding_place(
        session, type=kind.type, job_id=job.id, candidate_id=candidate_id, endorser_id=endorser_id
    )
    if holding is None:
        return job
    if holding.status == EndorsementStatus.DECLINED:
        # Final for this pair and job (ADR 0028), whoever said no; worded so
        # it doesn't invite a retry.
        raise ConflictError(
            f"They can't {kind.verb} you for this job"
            if asking
            else f"You can't {kind.verb} them for this job"
        )
    if not holding.is_expired:
        raise ConflictError(_taken(holding, kind, asking=asking))
    # The old one lapsed: store that, so it frees the pair's place.
    holding.status = EndorsementStatus.EXPIRED
    await repository.save(session, holding)
    return job


async def _add(
    session: AsyncSession, endorsement: Endorsement, kind: Kind, *, asking: bool
) -> Endorsement:
    try:
        return await repository.add(session, endorsement)
    except IntegrityError as exc:
        # The same one sent twice at once: the first stands.
        await session.rollback()
        raise ConflictError(
            "You've already asked them about this job"
            if asking
            else f"You've already {kind.past} them for this job"
        ) from exc


async def request_recommendation(
    session: AsyncSession,
    user: User,
    payload: RecommendationRequestCreate,
    sender: EmailSender,
    kind: Kind = RECOMMENDATION,
) -> RecommendationRead:
    """A candidate asks a connection to recommend them for an open job (5A.1-5A.2),
    optionally with one of their CV Builder CVs for the endorser to read (#170)."""
    if payload.cv_id is not None and not await cvs_repository.get_for_user(
        session, user.id, payload.cv_id
    ):
        raise UnprocessableError("Choose one of your own CVs.")
    job = await _open_place(
        session,
        user,
        kind,
        job_id=payload.job_id,
        candidate_id=user.id,
        endorser_id=payload.endorser_id,
    )
    endorsement = await _add(
        session,
        Endorsement(
            type=kind.type,
            initiated_by=Initiator.CANDIDATE,
            status=EndorsementStatus.REQUESTED,
            job_id=job.id,
            candidate_id=user.id,
            endorser_id=payload.endorser_id,
            request_note=payload.note or None,
            cv_id=payload.cv_id,
            expires_at=datetime.now(UTC) + REQUEST_LIFETIME,
        ),
        kind,
        asking=True,
    )

    company = await companies_repository.get(session, job.company_id)
    endorser = await auth_repository.get_by_id(session, endorsement.endorser_id)
    link = _link(endorsement, kind)
    await notify(
        session,
        endorsement.endorser_id,
        kind.requested,
        f"{user.full_name} asked you for a {kind.noun}",
        body=_for_job(job, company),
        link=link,
    )
    await _email_request(sender, endorser, user, job, company, link, kind)
    return await get_recommendation(session, user, endorsement.id, kind)


async def recommend_someone(
    session: AsyncSession,
    user: User,
    payload: RecommendationOffer,
    sender: EmailSender,
    kind: Kind = RECOMMENDATION,
) -> RecommendationRead:
    """Recommend a connection for an open job, unasked (5B.1-5B.3). It waits
    for their consent and reaches the company only if they agree (5B.4)."""
    job = await _open_place(
        session,
        user,
        kind,
        job_id=payload.job_id,
        candidate_id=payload.candidate_id,
        endorser_id=user.id,
    )
    offer = Endorsement(
        type=kind.type,
        initiated_by=Initiator.ENDORSER,
        status=EndorsementStatus.AWAITING_CONSENT,
        job_id=job.id,
        candidate_id=payload.candidate_id,
        endorser_id=user.id,
        recommendation=payload.recommendation,
        expires_at=datetime.now(UTC) + REQUEST_LIFETIME,
    )
    if kind is REFERRAL:
        # Offering is putting your name to it.
        await _vouch(session, offer)
    endorsement = await _add(session, offer, kind, asking=False)

    company = await companies_repository.get(session, job.company_id)
    candidate = await auth_repository.get_by_id(session, endorsement.candidate_id)
    link = _link(endorsement, kind)
    await notify(
        session,
        endorsement.candidate_id,
        kind.offered,
        f"{user.full_name} {kind.past} you",
        body=f"{_for_job(job, company)}. It needs your OK before it's sent.",
        link=link,
    )
    await _email_offer(sender, candidate, user, job, company, link, kind)
    return await get_recommendation(session, user, endorsement.id, kind)


# --- answering --------------------------------------------------------------


def _waiting(endorsement: Endorsement, status: EndorsementStatus) -> None:
    """It must still be waiting in `status` to be answered."""
    if endorsement.status == status and endorsement.is_expired:
        raise ConflictError(_GONE)
    if endorsement.status != status:
        raise ConflictError("This has already been answered")


async def _as(
    session: AsyncSession,
    user: User,
    endorsement_id: uuid.UUID,
    side: str,
    kind: Kind,
) -> repository.Row:
    """One the user is on `side` of. The other side can see it, but gets a
    404 for acting as this side, as an outsider would."""
    row = await _mine(session, user, endorsement_id, kind)
    mine = row[0].endorser_id if side == "endorser" else row[0].candidate_id
    if mine != user.id:
        raise NotFoundError(kind.not_found)
    return row


async def submit_recommendation(
    session: AsyncSession,
    user: User,
    endorsement_id: uuid.UUID,
    payload: RecommendationSubmit,
    kind: Kind = RECOMMENDATION,
) -> RecommendationRead:
    """The endorser writes and submits a requested recommendation (5A.5)."""
    endorsement, job, company = await _as(session, user, endorsement_id, "endorser", kind)
    _waiting(endorsement, EndorsementStatus.REQUESTED)
    if not _job_open(job):
        raise ConflictError(_JOB_CLOSED)
    if kind is REFERRAL:
        if not await connections.are_connected(session, user.id, endorsement.candidate_id):
            raise ConflictError("You're no longer connected")
        await _check_can_refer(session, user.id, company, asking=False)
        await _vouch(session, endorsement)
        endorsement.bonus_eligible = job.referral_bonus

    endorsement.recommendation = payload.recommendation
    endorsement.status = EndorsementStatus.SUBMITTED
    endorsement.responded_at = datetime.now(UTC)
    await repository.save(session, endorsement)
    await notify(
        session,
        endorsement.candidate_id,
        kind.submitted,
        f"{user.full_name} {kind.past} you",
        body=_for_job(job, company),
        link=_link(endorsement, kind),
    )
    return await get_recommendation(session, user, endorsement.id, kind)


async def accept_recommendation(
    session: AsyncSession,
    user: User,
    endorsement_id: uuid.UUID,
    kind: Kind = RECOMMENDATION,
) -> RecommendationRead:
    """The candidate agrees to be put forward; it goes to the company (5B.4, 5B.5)."""
    endorsement, job, company = await _as(session, user, endorsement_id, "candidate", kind)
    _waiting(endorsement, EndorsementStatus.AWAITING_CONSENT)
    if not _job_open(job):
        raise ConflictError(_JOB_CLOSED)
    if kind is REFERRAL:
        # The referrer may have changed jobs, or one side disconnected,
        # while this waited.
        if not (
            company.employees_can_refer
            and await connections.are_connected(session, user.id, endorsement.endorser_id)
            and await _works_at(session, endorsement.endorser_id, company)
        ):
            raise ConflictError("This referral can no longer be sent to the company")
        endorsement.bonus_eligible = job.referral_bonus

    endorsement.status = EndorsementStatus.SUBMITTED
    endorsement.responded_at = datetime.now(UTC)
    await repository.save(session, endorsement)
    await notify(
        session,
        endorsement.endorser_id,
        kind.accepted,
        f"{user.full_name} agreed to your {kind.noun}",
        body=f"{_for_job(job, company)}. It's been sent to the company.",
        link=_link(endorsement, kind),
    )
    return await get_recommendation(session, user, endorsement.id, kind)


async def decline_recommendation(
    session: AsyncSession,
    user: User,
    endorsement_id: uuid.UUID,
    payload: RecommendationDecline,
    kind: Kind = RECOMMENDATION,
) -> RecommendationRead:
    """Whoever it waits on says no, with an optional reason only they see:
    the endorser to a request (5A.6), or the candidate to being put forward
    (5B.4). Final for this pair and job."""
    endorsement, job, company = await _mine(session, user, endorsement_id, kind)
    if _answerer(endorsement) != user.id:
        raise NotFoundError(kind.not_found)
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
        kind.declined,
        f"{user.full_name} can't {kind.verb} you"
        if asked
        else f"{user.full_name} declined your {kind.noun}",
        body=_for_job(job, company),
        link=_link(endorsement, kind),
    )
    return await get_recommendation(session, user, endorsement.id, kind)


async def withdraw_recommendation(
    session: AsyncSession,
    user: User,
    endorsement_id: uuid.UUID,
    kind: Kind = RECOMMENDATION,
) -> RecommendationRead:
    """Either side takes it back while it's live: still waiting (asked, or
    for consent), or submitted and not yet acted on by the company (5C.5)."""
    endorsement, job, company = await _mine(session, user, endorsement_id, kind)
    await repository.lock(session, endorsement)
    if endorsement.company_status is not None:
        raise ConflictError(f"{company.name} has already answered, so it can't be withdrawn")
    live = (
        endorsement.status in WAITING and not endorsement.is_expired
    ) or endorsement.status == EndorsementStatus.SUBMITTED
    if not live:
        raise ConflictError(f"Only a live {kind.noun} can be withdrawn")

    endorsement.status = EndorsementStatus.WITHDRAWN
    endorsement.withdrawn_by = user.id
    await repository.save(session, endorsement)
    other = (
        endorsement.endorser_id if user.id == endorsement.candidate_id else endorsement.candidate_id
    )
    await notify(
        session,
        other,
        kind.withdrawn,
        f"{user.full_name} withdrew a {kind.noun}",
        body=_for_job(job, company),
        link=_link(endorsement, kind),
    )
    return await get_recommendation(session, user, endorsement.id, kind)


async def read_candidate_cv(
    session: AsyncSession,
    user: User,
    endorsement_id: uuid.UUID,
    storage: FileStorage,
    limiter: RateLimiter,
    kind: Kind = RECOMMENDATION,
) -> tuple[bytes, FileKind, str]:
    """The candidate's CV, for the endorser reviewing a waiting request (5A.4).
    Once answered, the CV is closed to them again. The CV Builder CV the
    candidate chose (#170), rendered now, else their uploaded CV."""
    endorsement, _, _ = await _as(session, user, endorsement_id, "endorser", kind)
    _waiting(endorsement, EndorsementStatus.REQUESTED)
    if endorsement.cv_id is not None:
        # Imported here: the CV module shows recommendations, so it imports this one.
        from app.modules.cvs import service as cvs

        await limiter.hit(CV_PDFS_PER_USER, str(user.id))
        file_name, pdf = await cvs.pdf_of(session, endorsement.candidate_id, endorsement.cv_id)
        return pdf, FileKind.PDF, file_name
    return await profiles.read_cv_for(session, endorsement.candidate_id, storage)


# --- "Draft with AI" (#146, Module 10.3) ------------------------------------

# Stands for the candidate's name, which the model is never given (ADR 0027).
_NAME_SLOT = "CANDIDATE_NAME"

# For both drafts. A model given these as facts turns them into odd sentences
# ("we both have a verified email") or into a note that was never written.
_DRAFT_RULES = (
    "Never mention emails, verification or the platform. Mention a shared "
    "university or employer only as background in a few natural words, or not at "
    "all, and never as an 'affiliation' or 'common background'. If there is no candidate_note, say nothing about what the candidate "
    "told you. "
)

_SHARED = {
    VerificationKind.UNIVERSITY: "both have a verified email at the same university",
    VerificationKind.EMPLOYER: "both have a verified email at the same employer",
}

_DRAFT_TASK = AiTask(
    kind=AiTaskKind.RECOMMENDATION_DRAFT,
    instructions=(
        "You help someone write a recommendation for a candidate applying to a "
        "job. The data has the candidate's profile, the job, matched_skills "
        "(skills the job asks for that the candidate lists), verified_in_common "
        "(what the platform has checked the writer and candidate share, often "
        "nothing) and candidate_note (what the candidate wrote when asking). "
        "Write a first-person draft, as the recommender, of 90 to 140 words in "
        "2 short paragraphs: say who you recommend and for which role; connect "
        "two or three concrete things from their profile to what the job requires, "
        "naming matched skills; end with one plain sentence recommending them. "
        "The recommender will add what they saw themselves, so do not write as if "
        "they had watched the work: say 'their profile shows' or 'they have "
        "built'. No openers or closers such as 'I am pleased to recommend', "
        "'confidently endorse', 'without hesitation' or 'immediate value'. "
        "Use only facts in the data. Do not invent projects, numbers, years or "
        "how the two know each other. verified_in_common only means they share "
        "that place: never claim they worked or studied together. The note is "
        "the candidate's own claim: use what is relevant, but do not present it "
        "as something the writer saw. Write plainly, with no empty praise such "
        'as "hardworking", "team player" or "passionate". '
        f"{_DRAFT_RULES}"
        f"You are not given the candidate's name: write {_NAME_SLOT} where it "
        'first belongs, and "they" after that. Never write [name] or mention '
        "contact details. "
        'Reply as JSON: {"recommendation": "..."}.'
    ),
    output=RecommendationDraft,
)

# A referral is an employee vouching to their own hiring team, not a reference.
_REFERRAL_DRAFT_TASK = AiTask(
    kind=AiTaskKind.REFERRAL_DRAFT,
    instructions=(
        "You help an employee write a referral: a short note to their own "
        "company's hiring team, putting a candidate forward for an open role. The "
        "writer works at the company in the data. The data also has the "
        "candidate's profile, the job, matched_skills (skills the job asks for "
        "that the candidate lists), verified_in_common (what the platform has "
        "checked the writer and candidate share, often nothing) and "
        "candidate_note (what the candidate wrote when asking). "
        "Write a first-person draft, as the employee, of 70 to 120 words in 1 or "
        "2 short paragraphs: open by saying whom you are referring and for which "
        "role; give the one or two strongest reasons they fit what the job "
        "requires, naming matched skills; end by asking the hiring team to "
        "consider them for an interview. It is a note to colleagues, so be "
        "direct: no greeting, no sign-off, and not the style of a reference "
        "letter. "
        "Use only facts in the data. Do not invent projects, numbers, years or "
        "how the two know each other. verified_in_common only means they share "
        "that place: never claim they worked or studied together. The note is "
        "the candidate's own claim: if you use it, say that they told you, as in "
        '"they tell me they ...". Say nothing about the company\'s tools, team or '
        "plans beyond what the job lists. Write plainly, with no empty praise such "
        'as "hardworking", "team player" or "passionate". '
        f"{_DRAFT_RULES}"
        f"You are not given the candidate's name: write {_NAME_SLOT} where it "
        'first belongs, and "they" after that. Never write [name] or mention '
        "contact details. "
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
    kind: Kind = RECOMMENDATION,
) -> RecommendationDraft:
    """A draft from the candidate's profile, their note and the job - no names
    or contact details go in. The endorser edits it before submitting.
    A referral has its own prompt, and also names the company hiring."""
    endorsement, job, company = await _as(session, user, endorsement_id, "endorser", kind)
    _waiting(endorsement, EndorsementStatus.REQUESTED)
    if not _job_open(job):
        raise ConflictError(_JOB_CLOSED)
    candidate = await profiles.get_public_profile(session, endorsement.candidate_id)
    shared = await connections.shared_verifications(session, user.id, endorsement.candidate_id)

    def safe(text: str | None) -> str | None:
        return redact(text, candidate.full_name, user.full_name) if text else None

    listed = {skill.lower() for skill in candidate.skills}
    data = {
        "candidate": {
            "headline": safe(candidate.headline),
            "bio": safe(candidate.bio),
            "skills": candidate.skills,
            "job_title": safe(candidate.job_title),
        },
        "job": {"title": job.title, "requirements": job.requirements, "skills": job.skills},
        "matched_skills": [skill for skill in job.skills if skill.lower() in listed],
        "verified_in_common": sorted(_SHARED[kind] for kind in shared if kind in _SHARED),
    }
    if endorsement.request_note:
        data["candidate_note"] = safe(endorsement.request_note)
    task = _DRAFT_TASK
    if kind is REFERRAL:
        task = _REFERRAL_DRAFT_TASK
        data["company"] = company.name
    draft = await ai_ask(session, llm, limiter, user.id, task, data)
    # Put in here, after the model and the cache have had their turn.
    text = draft.recommendation.replace(_NAME_SLOT, candidate.full_name)
    return RecommendationDraft(recommendation=text)


# --- what a company sees (#147, Module 5C.1) -----------------------------------


async def submitted_counts(session: AsyncSession, job_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """How many recommendations and referrals each job has received."""
    return await repository.submitted_counts(session, job_ids, types=list(_KINDS))


def _for_company(
    e: Endorsement,
    people: dict[uuid.UUID, connections.PersonSummary],
    types: dict,
) -> CompanyRecommendation:
    return CompanyRecommendation(
        id=e.id,
        type=e.type,
        recommender=people[e.endorser_id],
        candidate=people[e.candidate_id],
        relationship=types[(e.endorser_id, e.candidate_id)],
        recommendation=e.recommendation or "",
        submitted_at=e.responded_at or e.created_at,
        reference_code=e.reference_code,
        bonus_eligible=e.bonus_eligible,
        company_status=e.company_status,
    )


async def list_for_job(
    session: AsyncSession, job_id: uuid.UUID, *, limit: int, offset: int
) -> CompanyRecommendationPage:
    """The submitted recommendations and referrals for one job, newest first.
    The caller has already checked the user may see this company's job. Three
    queries a page: the count, the rows, and the people with how each pair
    knows each other."""
    rows, total = await repository.list_submitted_for_job(
        session, job_id, types=list(_KINDS), limit=limit, offset=offset
    )
    ids = {e.candidate_id for e in rows} | {e.endorser_id for e in rows}
    people = await connections.people(session, ids)
    types = await connections.pair_types(session, [(e.endorser_id, e.candidate_id) for e in rows])
    items = [
        _for_company(e, people, types)
        for e in rows
        # A deactivated person's recommendations drop out, as in the other lists.
        if e.candidate_id in people and e.endorser_id in people
    ]
    return CompanyRecommendationPage(items=items, total=total)


async def answer(
    session: AsyncSession,
    job: Job,
    company: Company,
    endorsement_id: uuid.UUID,
    status: CompanyStatus,
) -> CompanyRecommendation:
    """The company's answer to something submitted for its job (ADR 0032,
    decision 8). The caller has already checked the user may answer for this
    company. It can be corrected, and both people are told each time it
    changes."""
    row = await repository.get(session, endorsement_id)
    if row is None or row[0].job_id != job.id:
        raise NotFoundError("Nothing like that was submitted for this job")
    endorsement = row[0]
    await repository.lock(session, endorsement)
    ids = {endorsement.candidate_id, endorsement.endorser_id}
    people = await connections.people(session, ids)
    if endorsement.status != EndorsementStatus.SUBMITTED or not ids <= people.keys():
        raise NotFoundError("Nothing like that was submitted for this job")

    changed = endorsement.company_status != status
    if changed:
        endorsement.company_status = status
        endorsement.company_responded_at = datetime.now(UTC)
        await repository.save(session, endorsement)
        kind = _KINDS[endorsement.type]
        said = f"{company.name} {_ANSWERS[status]}"
        candidate = people[endorsement.candidate_id].full_name
        for user_id, title in (
            (endorsement.candidate_id, f"{said} your {kind.noun}"),
            (endorsement.endorser_id, f"{said} your {kind.noun} for {candidate}"),
        ):
            await notify(
                session,
                user_id,
                kind.answered,
                title,
                body=_for_job(job, company),
                link=_link(endorsement, kind),
            )
    pair = (endorsement.endorser_id, endorsement.candidate_id)
    return _for_company(endorsement, people, await connections.pair_types(session, [pair]))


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
