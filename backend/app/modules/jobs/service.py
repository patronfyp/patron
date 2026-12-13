"""Business rules for jobs (ADR 0025): only the company's own team sees them,
interviewers can't change them, and a job moves draft -> open -> closed.

    draft --publish--> open --close--> closed --reopen--> open
                        |  (past expires_at: shown and treated as "expired")
                        +--reopen--> open (a fresh expiry)

Only a draft can be deleted: a published job may already have referrals
pointing at it, so it is closed instead.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AiUnavailableError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnprocessableError,
)
from app.core.llm import LLMClient
from app.core.rate_limit import RateLimiter
from app.core.redaction import redact
from app.modules.ai.models import AiTaskKind
from app.modules.ai.service import AiTask
from app.modules.ai.service import ask as ai_ask
from app.modules.auth.models import User
from app.modules.companies import repository as companies_repository
from app.modules.companies.models import Company, MemberRole
from app.modules.cvs import repository as cvs_repository
from app.modules.cvs.experience import years_of_experience
from app.modules.cvs.schemas import CvData
from app.modules.endorsements import service as endorsements
from app.modules.endorsements.models import CompanyStatus
from app.modules.endorsements.schemas import (
    CompanyRecommendation,
    CompanyRecommendationPage,
)
from app.modules.profiles import service as profiles
from app.modules.skills import service as skills_service

from . import matching, repository, salary
from .models import Job, JobStatus
from .schemas import (
    MIN_DESCRIPTION,
    JobCard,
    JobCardPage,
    JobCreate,
    JobDescriptionDraft,
    JobDescriptionDraftRequest,
    JobDetail,
    JobMatch,
    JobPage,
    JobPublish,
    JobRead,
    JobSearch,
    JobUpdate,
    MatchExplanation,
    SalaryEstimate,
    SalaryEstimateRequest,
)

_WRITERS = {MemberRole.OWNER, MemberRole.RECRUITER, MemberRole.HIRING_MANAGER}
# Fields that may be cleared with null while a draft; the rest are required.
_CLEARABLE = {"salary_min", "salary_max", "description", "requirements", "job_type", "level"}
# What a job must have before it can be published, and keep while open.
_NEEDED_TO_PUBLISH = {
    "description": "a description",
    "job_type": "a job type",
    "level": "a level",
}


async def _company_id(session: AsyncSession, user: User, *, write: bool) -> uuid.UUID:
    membership = await companies_repository.get_membership(session, user.id)
    if membership is None:
        raise NotFoundError("You don't belong to a company yet")
    company, member = membership
    if write and member.role not in _WRITERS:
        raise ForbiddenError("Interviewers can't change the company's jobs")
    return company.id


async def _get(session: AsyncSession, company_id: uuid.UUID, job_id: uuid.UUID) -> Job:
    job = await repository.get(session, company_id, job_id)
    if job is None:
        raise NotFoundError("No such job at your company")
    return job


# A company cannot pile up postings without end (#227). Closed and expired jobs
# are not counted: only what is live, and what is waiting to be.
MAX_OPEN_JOBS = 30
MAX_DRAFTS = 20


async def _refuse_a_duplicate(
    session: AsyncSession,
    company_id: uuid.UUID,
    *,
    title: str,
    location: str,
    exclude_id: uuid.UUID | None = None,
) -> None:
    """One draft or open job per title and location. The answer says which one."""
    existing = await repository.find_duplicate(
        session, company_id, title=title, location=location, exclude_id=exclude_id
    )
    if existing is None:
        return
    which = "a draft" if existing.status == JobStatus.DRAFT else "this job open"
    error = ConflictError(
        f"Your company already has {which} with this title and location. "
        "Edit that one, or change the title or location."
    )
    error.extra["existing_job_id"] = str(existing.id)
    raise error


async def _refuse_too_many_drafts(session: AsyncSession, company_id: uuid.UUID) -> None:
    drafts = await repository.count_for_company(
        session, company_id, status=JobStatus.DRAFT, now=datetime.now(UTC)
    )
    if drafts >= MAX_DRAFTS:
        raise ConflictError(
            f"Your company has {MAX_DRAFTS} drafts already. Publish or delete one first."
        )


async def _refuse_too_many_open(session: AsyncSession, company_id: uuid.UUID) -> None:
    live = await repository.count_for_company(
        session, company_id, status=JobStatus.OPEN, now=datetime.now(UTC)
    )
    if live >= MAX_OPEN_JOBS:
        raise ConflictError(f"Your company has {MAX_OPEN_JOBS} open jobs already. Close one first.")


def _check_salary(job: Job) -> None:
    if (
        job.salary_min is not None
        and job.salary_max is not None
        and job.salary_min > job.salary_max
    ):
        raise UnprocessableError("The minimum salary can't be more than the maximum.")


def _missing_to_publish(job: Job) -> list[str]:
    missing = [label for field, label in _NEEDED_TO_PUBLISH.items() if not getattr(job, field)]
    if (
        job.description
        and len(job.description) < MIN_DESCRIPTION
        and "a description" not in missing
    ):
        missing.append(f"a description of at least {MIN_DESCRIPTION} characters")
    return missing


def _open(job: Job, open_days: int) -> None:
    now = datetime.now(UTC)
    job.status = JobStatus.OPEN
    job.published_at = now
    job.expires_at = now + timedelta(days=open_days)
    job.closed_at = None


async def list_jobs(
    session: AsyncSession, user: User, *, status: str | None, limit: int, offset: int
) -> JobPage:
    """The company's jobs, newest first. Interviewers can read them."""
    company_id = await _company_id(session, user, write=False)
    jobs, total = await repository.list_for_company(
        session, company_id, status=status, now=datetime.now(UTC), limit=limit, offset=offset
    )
    counts = await endorsements.submitted_counts(session, [job.id for job in jobs])
    items = [_read(job, counts) for job in jobs]
    return JobPage(items=items, total=total)


def _read(job: Job, counts: dict[uuid.UUID, int]) -> JobRead:
    return JobRead.model_validate(job).model_copy(
        update={"recommendation_count": counts.get(job.id, 0)}
    )


async def get_job(session: AsyncSession, user: User, job_id: uuid.UUID) -> JobRead:
    company_id = await _company_id(session, user, write=False)
    job = await _get(session, company_id, job_id)
    return _read(job, await endorsements.submitted_counts(session, [job.id]))


async def list_job_recommendations(
    session: AsyncSession, user: User, job_id: uuid.UUID, *, limit: int, offset: int
) -> CompanyRecommendationPage:
    """The recommendations submitted for one of the company's jobs (5C.1). Any
    member of the company can read them, interviewers too; anyone else gets a
    404. Open, closed and expired jobs alike."""
    company_id = await _company_id(session, user, write=False)
    job = await _get(session, company_id, job_id)
    return await endorsements.list_for_job(session, job.id, limit=limit, offset=offset)


async def answer_job_recommendation(
    session: AsyncSession,
    user: User,
    job_id: uuid.UUID,
    endorsement_id: uuid.UUID,
    status: CompanyStatus,
) -> CompanyRecommendation:
    """The company's owner or a recruiter answers; interviewers only read."""
    company_id = await _company_id(session, user, write=True)
    job = await _get(session, company_id, job_id)
    company = await companies_repository.get(session, company_id)
    return await endorsements.answer(session, job, company, endorsement_id, status)


async def create_job(session: AsyncSession, user: User, payload: JobCreate) -> JobRead:
    """A new job always starts as a draft."""
    company_id = await _company_id(session, user, write=True)
    await _refuse_a_duplicate(session, company_id, title=payload.title, location=payload.location)
    await _refuse_too_many_drafts(session, company_id)
    fields = payload.model_dump(mode="json", exclude_none=True)
    job = Job(company_id=company_id, created_by=user.id, **fields)
    await skills_service.record(session, [], job.skills or [])
    return JobRead.model_validate(await repository.add(session, job))


async def update_job(
    session: AsyncSession, user: User, job_id: uuid.UUID, payload: JobUpdate
) -> JobRead:
    """Change only the fields sent. An open job can't lose what publishing needs."""
    company_id = await _company_id(session, user, write=True)
    job = await _get(session, company_id, job_id)
    sent = payload.model_dump(mode="json", exclude_unset=True)
    if job.status != JobStatus.CLOSED and ("title" in sent or "location" in sent):
        await _refuse_a_duplicate(
            session,
            company_id,
            # An explicit null is refused below, with its own message.
            title=sent.get("title") or job.title,
            location=sent.get("location") or job.location,
            exclude_id=job.id,
        )
    skills_before = list(job.skills or [])
    for field, value in sent.items():
        if value is None and field not in _CLEARABLE:
            raise UnprocessableError(f"{field} can't be empty")
        if field == "skills" and value is None:
            value = []
        setattr(job, field, value)
    _check_salary(job)
    if job.status == JobStatus.OPEN and (missing := _missing_to_publish(job)):
        raise UnprocessableError(f"An open job needs {', '.join(missing)}.")
    await skills_service.record(session, skills_before, job.skills or [])
    return JobRead.model_validate(await repository.save(session, job))


async def publish_job(
    session: AsyncSession, user: User, job_id: uuid.UUID, payload: JobPublish
) -> JobRead:
    """Open a draft for `open_days` days. It must have everything a posting needs."""
    company_id = await _company_id(session, user, write=True)
    job = await _get(session, company_id, job_id)
    if job.status != JobStatus.DRAFT:
        raise ConflictError("Only a draft can be published; reopen a closed job instead.")
    if missing := _missing_to_publish(job):
        raise UnprocessableError(f"To publish, add {', '.join(missing)}.")
    await _refuse_too_many_open(session, company_id)
    _open(job, payload.open_days)
    return JobRead.model_validate(await repository.save(session, job))


async def close_job(session: AsyncSession, user: User, job_id: uuid.UUID) -> JobRead:
    """Stop taking candidates. An expired job can be closed too (it then stays closed)."""
    company_id = await _company_id(session, user, write=True)
    job = await _get(session, company_id, job_id)
    if job.status != JobStatus.OPEN:
        raise ConflictError("Only an open job can be closed.")
    job.status = JobStatus.CLOSED
    job.closed_at = datetime.now(UTC)
    return JobRead.model_validate(await repository.save(session, job))


async def reopen_job(
    session: AsyncSession, user: User, job_id: uuid.UUID, payload: JobPublish
) -> JobRead:
    """Open a closed or expired job again, with a fresh expiry."""
    company_id = await _company_id(session, user, write=True)
    job = await _get(session, company_id, job_id)
    if job.status == JobStatus.DRAFT:
        raise ConflictError("A draft is published, not reopened.")
    if job.status == JobStatus.OPEN and not job.is_expired:
        raise ConflictError("This job is already open.")
    if missing := _missing_to_publish(job):
        raise UnprocessableError(f"To reopen, add {', '.join(missing)}.")
    await _refuse_a_duplicate(
        session, company_id, title=job.title, location=job.location, exclude_id=job.id
    )
    await _refuse_too_many_open(session, company_id)
    _open(job, payload.open_days)
    return JobRead.model_validate(await repository.save(session, job))


async def delete_job(session: AsyncSession, user: User, job_id: uuid.UUID) -> None:
    """Delete a draft. A published job is closed instead, never deleted."""
    company_id = await _company_id(session, user, write=True)
    job = await _get(session, company_id, job_id)
    if job.status != JobStatus.DRAFT:
        raise ConflictError("Only a draft can be deleted; close a published job instead.")
    await repository.delete(session, job)


# --- The jobs board (#130, ADR 0026): any signed-in user. ---


def _card[Card: JobCard](
    cls: type[Card],
    job: Job,
    company: Company,
    saved: bool,
    candidate: matching.Candidate | None = None,
) -> Card:
    fields = {name: getattr(job, name) for name in cls.model_fields if hasattr(job, name)}
    found = matching.match(job, candidate)
    return cls.model_validate(
        {
            **fields,
            "status": job.status,
            "company": company,
            "saved": saved,
            "match": found.score if found else None,
        }
    )


async def _years_of_experience(session: AsyncSession, user_id: uuid.UUID) -> float | None:
    """From the dates on their most recently edited CV, if it has any."""
    stored = await cvs_repository.latest_data(session, user_id)
    if stored is None:
        return None
    try:
        data = CvData.model_validate(stored)
    except ValueError:
        return None
    return years_of_experience(data, datetime.now(UTC).date())


async def _candidate(session: AsyncSession, user: User) -> matching.Candidate | None:
    """The user as a match candidate: one profile and one CV lookup for a whole
    page of cards."""
    profile = await profiles.get_profile(session, user.id)
    if profile is None or not profile.skills:
        return None  # nothing can be scored, so the CV is not read
    return matching.candidate_from(profile, await _years_of_experience(session, user.id))


def _visible(job: Job) -> bool:
    return job.status == JobStatus.OPEN and not job.is_expired


# Ranking by match scores jobs here, not in SQL (ADR 0029: plain arithmetic on
# the profile), so only this many of the newest matching jobs are ranked.
_RANKED_JOBS = 300


async def search_board(
    session: AsyncSession,
    user: User,
    search: JobSearch,
    *,
    limit: int,
    offset: int,
    best_match_first: bool = False,
    for_you: bool = False,
) -> JobCardPage:
    """Open jobs matching every filter, newest first. Three queries per page:
    the count, the rows, and the user's profile for the match score.

    `best_match_first` puts the best fit at the top; `for_you` keeps only jobs
    that list at least one skill the user has, best first. Both rank the newest
    300 matching jobs, so `total` never counts past that. Without skills on the
    profile nothing can be scored: the order stays newest first, and "for you"
    is empty."""
    candidate = await _candidate(session, user)
    if not (best_match_first or for_you):
        rows, total = await repository.search_board(
            session, user.id, search, now=datetime.now(UTC), limit=limit, offset=offset
        )
        return JobCardPage(items=[_card(JobCard, *row, candidate) for row in rows], total=total)

    pool, _ = await repository.search_board(
        session, user.id, search, now=datetime.now(UTC), limit=_RANKED_JOBS, offset=0
    )
    scored = [(row, matching.match(row[0], candidate)) for row in pool]
    if for_you:
        scored = [(row, found) for row, found in scored if found and found.matched_skills]
    # Stable: jobs with the same score (or none) keep their newest-first order.
    scored.sort(key=lambda pair: -(pair[1].score if pair[1] else -1))
    page = scored[offset : offset + limit]
    return JobCardPage(
        items=[_card(JobCard, *row, candidate) for row, _ in page], total=len(scored)
    )


async def _board_row(
    session: AsyncSession, user: User, job_id: uuid.UUID
) -> tuple[Job, Company, bool]:
    """An open job, or any job of the user's own company. Anything else is a
    404, so drafts and closed jobs don't show that they exist."""
    row = await repository.get_board_job(session, user.id, job_id)
    if row is None:
        raise NotFoundError("No such job")
    job, company, _ = row
    if not _visible(job):
        membership = await companies_repository.get_membership(session, user.id)
        if membership is None or membership[0].id != company.id:
            raise NotFoundError("No such job")
    return row


async def job_for_user(session: AsyncSession, user: User, job_id: uuid.UUID) -> Job:
    """A job the user may see on the board (open, or their own company's), for
    another module to work with, such as tailoring a CV (#171). 404 otherwise."""
    job, _, _ = await _board_row(session, user, job_id)
    return job


async def get_board_job(session: AsyncSession, user: User, job_id: uuid.UUID) -> JobDetail:
    job, company, saved = await _board_row(session, user, job_id)
    return _card(JobDetail, job, company, saved, await _candidate(session, user))


async def list_saved(session: AsyncSession, user: User, *, limit: int, offset: int) -> JobCardPage:
    """My saved jobs, last saved first. Closed and expired ones stay, marked."""
    rows, total = await repository.list_saved(session, user.id, limit=limit, offset=offset)
    candidate = await _candidate(session, user)
    return JobCardPage(items=[_card(JobCard, *row, candidate) for row in rows], total=total)


async def save_job(session: AsyncSession, user: User, job_id: uuid.UUID) -> None:
    """Only an open job can be saved. Saving twice is fine."""
    row = await repository.get_board_job(session, user.id, job_id)
    if row is None or not _visible(row[0]):
        raise NotFoundError("No such open job")
    await repository.save_job(session, user.id, job_id)


async def unsave_job(session: AsyncSession, user: User, job_id: uuid.UUID) -> None:
    """Works whatever the job's status now; unsaving twice is fine."""
    await repository.unsave_job(session, user.id, job_id)


# --- "Write with AI" (#141, Module 10.5) ------------------------------------

_DESCRIPTION_TASK = AiTask(
    kind=AiTaskKind.JOB_DESCRIPTION,
    instructions=(
        "You write job postings for a hiring platform in Pakistan. Given a "
        "role's title, level, job type, work mode, skills, the recruiter's own "
        "notes and the company's industry and size, write two plain-text "
        "fields, with no markdown. description (120 to 220 words): one short "
        "paragraph on what the role is for, a blank line, then the line "
        '"What you will do:" and 4 to 6 lines each starting with "- ". '
        "requirements (60 to 120 words): 4 to 7 lines each starting with "
        '"- ", what a candidate must have; add the line "Nice to have:" and up '
        "to 3 more lines only if the notes or skills support them. Match the "
        "expectations to the level: never ask a junior or intern for years of "
        "experience. Include what the notes ask for. Do not invent a company "
        "name, products, salary, benefits, location or years of experience that "
        'nothing supports. No buzzwords such as "rockstar", "ninja", '
        '"fast-paced" or "passionate", and nothing about age, gender, marital '
        "status or religion. "
        'Reply as JSON: {"description": "...", "requirements": "..."}.'
    ),
    output=JobDescriptionDraft,
)


async def draft_description(
    session: AsyncSession,
    user: User,
    llm: LLMClient,
    limiter: RateLimiter,
    payload: JobDescriptionDraftRequest,
) -> JobDescriptionDraft:
    """A description + requirements draft from the role's basic details. The
    recruiter edits it before anything is saved (#141)."""
    company_id = await _company_id(session, user, write=True)
    company = await companies_repository.get(session, company_id)
    data = payload.model_dump(mode="json", exclude_none=True)
    if payload.notes:
        data["notes"] = redact(payload.notes)
    # Enough to set the tone. Not the name, so nothing is "known" about them.
    data["company"] = {"industry": company.industry, "size": f"{company.size} people"}
    return await ai_ask(session, llm, limiter, user.id, _DESCRIPTION_TASK, data)


# --- Match score and its explanation (#142, Module 10.2, ADR 0029) ----------

_MATCH_TASK = AiTask(
    kind=AiTaskKind.MATCH_EXPLANATION,
    instructions=(
        "You explain to a job seeker why a job does or does not fit them. You are "
        "given a match percentage that was already worked out, the skills the job "
        "wants that they have and lack, the job, and their headline, skills and "
        "preferences. Speak to them as 'you'. Do not change the percentage or give "
        "another one. Do not invent skills, experience, employers or facts that are "
        "not given. Keep it short and specific. "
        'Reply as JSON: {"summary": "one or two sentences", '
        '"strengths": ["at most 3 short points"], "gaps": ["at most 3 short points"]}.'
    ),
    output=MatchExplanation,
)

# The posting's own text is capped, so one long job can't cost a long prompt.
_MAX_POSTING_CHARS = 2000


async def job_match(
    session: AsyncSession,
    user: User,
    llm: LLMClient,
    limiter: RateLimiter,
    job_id: uuid.UUID,
) -> JobMatch:
    """The score for one job, the skills behind it, and an AI explanation.

    The explanation is the only part that can be missing: with the AI down the
    score still comes back, since it doesn't need it. Over the AI limit is a 429.
    """
    job, _, _ = await _board_row(session, user, job_id)
    candidate = await _candidate(session, user)
    found = matching.match(job, candidate)
    if found is None or candidate is None:
        return JobMatch(score=None, matched_skills=[], missing_skills=[], explanation=None)

    # No name, email or phone: only what the explanation needs (ADR 0027).
    data = {
        "match_percent": found.score,
        "skills_you_have_that_the_job_wants": found.matched_skills,
        "skills_the_job_wants_that_you_lack": found.missing_skills,
        "job": {
            "title": job.title,
            "level": job.level,
            "work_mode": job.work_mode,
            "location": job.location,
            "description": (job.description or "")[:_MAX_POSTING_CHARS],
            "requirements": (job.requirements or "")[:_MAX_POSTING_CHARS],
        },
        "you": {
            "headline": candidate.headline,
            "skills": sorted(candidate.skills),
            "work_mode": candidate.work_mode,
            "places": list(candidate.locations),
        },
    }
    try:
        explanation = await ai_ask(session, llm, limiter, user.id, _MATCH_TASK, data)
    except AiUnavailableError:
        explanation = None
    return JobMatch(
        score=found.score,
        matched_skills=found.matched_skills,
        missing_skills=found.missing_skills,
        explanation=explanation,
    )


# Enough of the market to compare with, without reading every job ever posted.
_SALARY_SAMPLE = 500


async def salary_estimate(
    session: AsyncSession,
    llm: LLMClient,
    limiter: RateLimiter,
    user: User,
    payload: SalaryEstimateRequest,
) -> SalaryEstimate:
    """The AI's market estimate for this role and place, beside the range of our
    own open jobs like it. With the AI down, ours is still returned."""
    rows = await repository.open_salaries(session, datetime.now(UTC), limit=_SALARY_SAMPLE)
    ours = salary.guide(rows, title=payload.title, level=payload.level, skills=payload.skills)
    data = {
        "title": redact(payload.title),
        "city": redact(payload.location) if payload.location else "not given",
        "level": payload.level,
        "job_type": payload.job_type,
        "work_mode": payload.work_mode,
        "skills": payload.skills,
    }
    try:
        draft = await ai_ask(session, llm, limiter, user.id, salary.TASK, data)
    except AiUnavailableError:
        return SalaryEstimate(market=None, ours=ours)
    return SalaryEstimate(market=salary.checked(draft), ours=ours)
