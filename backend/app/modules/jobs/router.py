"""Job endpoints for the signed-in user's company (ADR 0025)."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Query, status

from app.api.deps import CurrentUser, LimiterDep, LLMDep, SessionDep
from app.core.rate_limit import (
    COMPANY_ANSWERS_PER_USER,
    JOB_CREATES_PER_USER,
    JOB_PUBLISHES_PER_USER,
    JOB_SEARCH_PER_USER,
)
from app.modules.endorsements.schemas import (
    CompanyRecommendation,
    CompanyRecommendationPage,
    CompanyResponse,
)
from app.modules.profiles.models import WorkMode

from . import service
from .models import JobLevel, JobType
from .schemas import (
    BOARD_PAGE_SIZE,
    MAX_BOARD_PAGE,
    MAX_FILTER_SKILLS,
    MAX_SALARY,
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
    SalaryEstimate,
    SalaryEstimateRequest,
)

router = APIRouter(prefix="/companies/me/jobs", tags=["jobs"])
# The jobs board (#130): open jobs for any signed-in user.
board_router = APIRouter(prefix="/jobs", tags=["jobs board"])

_UNAUTHORIZED = {401: {"description": "Missing, invalid or expired access token"}}
_NO_COMPANY = {404: {"description": "You don't belong to a company yet"}}
_NOT_WRITER = {403: {"description": "Interviewers can't change jobs"}}
_NO_JOB = {404: {"description": "No company, or no such job at it"}}

PublishBody = Annotated[JobPublish, Body(default_factory=JobPublish)]


@router.get(
    "",
    response_model=JobPage,
    summary="List my company's jobs",
    responses={**_UNAUTHORIZED, **_NO_COMPANY, 422: {"description": "Bad status, limit or offset"}},
)
async def list_jobs(
    current_user: CurrentUser,
    session: SessionDep,
    job_status: Annotated[
        Literal["draft", "open", "closed", "expired"] | None, Query(alias="status")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> JobPage:
    """Newest first, `limit` at a time, optionally one status. Interviewers can read."""
    return await service.list_jobs(
        session, current_user, status=job_status, limit=limit, offset=offset
    )


@router.get(
    "/{job_id}/recommendations",
    response_model=CompanyRecommendationPage,
    summary="Recommendations and referrals submitted for a job",
    responses={**_UNAUTHORIZED, **_NO_JOB, 422: {"description": "Bad limit or offset"}},
)
async def list_job_recommendations(
    job_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CompanyRecommendationPage:
    """Submitted ones only, newest first, each with its `type`: who recommended
    or referred whom, how they know each other, and what was written (5C.1). Any member of the company can read
    them, interviewers too. Never a request that is still waiting, or one that
    was declined, withdrawn or has expired."""
    return await service.list_job_recommendations(
        session, current_user, job_id, limit=limit, offset=offset
    )


@router.put(
    "/{job_id}/recommendations/{endorsement_id}/response",
    response_model=CompanyRecommendation,
    summary="Answer a recommendation or referral",
    responses={
        **_UNAUTHORIZED,
        403: {"description": "Interviewers can only read"},
        404: {"description": "No company, job or submitted item like that"},
        422: {"description": "Not reviewed, shortlisted or rejected"},
        429: {"description": "Over 100 this hour"},
    },
)
async def answer_job_recommendation(
    job_id: uuid.UUID,
    endorsement_id: uuid.UUID,
    payload: CompanyResponse,
    current_user: CurrentUser,
    session: SessionDep,
    limiter: LimiterDep,
) -> CompanyRecommendation:
    """Reviewed, shortlisted or rejected. It can be changed, and the candidate
    and the endorser are told. Neither can withdraw it afterwards."""
    await limiter.hit(COMPANY_ANSWERS_PER_USER, str(current_user.id))
    return await service.answer_job_recommendation(
        session, current_user, job_id, endorsement_id, payload.status
    )


@router.post(
    "",
    response_model=JobRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a job",
    responses={
        **_UNAUTHORIZED,
        **_NO_COMPANY,
        **_NOT_WRITER,
        409: {
            "description": "The same title and location is already a draft or open "
            "(`existing_job_id` says which), or 20 drafts already"
        },
        422: {
            "description": "Invalid fields: contact details or repeated punctuation or all "
            "capitals in the title, contact details in the description, a salary of 0 or "
            "minimum above maximum"
        },
    },
)
async def create_job(
    payload: JobCreate, current_user: CurrentUser, session: SessionDep, limiter: LimiterDep
) -> JobRead:
    """Add a role your company is hiring for. It starts as a draft.

    A posting carries no email address, phone number or link, a title does not shout,
    and a company has one draft or open job per title and location. A very wide salary
    range is saved, with a message in `warnings`."""
    await limiter.hit(JOB_CREATES_PER_USER, str(current_user.id))
    return await service.create_job(session, current_user, payload)


@router.post(
    "/ai/description",
    response_model=JobDescriptionDraft,
    summary="Draft a job description with AI",
    responses={
        **_UNAUTHORIZED,
        **_NO_COMPANY,
        **_NOT_WRITER,
        422: {"description": "Invalid fields"},
        429: {"description": "Over the AI limit"},
        503: {"description": "AI is unavailable right now"},
    },
)
async def draft_job_description(
    payload: JobDescriptionDraftRequest,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> JobDescriptionDraft:
    """A description and requirements draft from the role's title, level, type,
    work mode, skills and the recruiter's own notes. They edit it before
    saving - nothing here is written to a job."""
    return await service.draft_description(session, current_user, llm, limiter, payload)


@router.get(
    "/{job_id}",
    response_model=JobRead,
    summary="Get one of my company's jobs",
    responses={**_UNAUTHORIZED, **_NO_JOB},
)
async def get_job(job_id: uuid.UUID, current_user: CurrentUser, session: SessionDep) -> JobRead:
    return await service.get_job(session, current_user, job_id)


@router.patch(
    "/{job_id}",
    response_model=JobRead,
    summary="Update a job",
    responses={
        **_UNAUTHORIZED,
        **_NO_JOB,
        **_NOT_WRITER,
        409: {"description": "The new title and location is already a draft or open job"},
        422: {
            "description": "Invalid fields (the same rules as adding a job), or an open job "
            "losing a required field"
        },
    },
)
async def update_job(
    job_id: uuid.UUID, payload: JobUpdate, current_user: CurrentUser, session: SessionDep
) -> JobRead:
    """Change only the fields sent. Send null to clear an optional field."""
    return await service.update_job(session, current_user, job_id, payload)


@router.post(
    "/{job_id}/publish",
    response_model=JobRead,
    summary="Publish a draft",
    responses={
        **_UNAUTHORIZED,
        **_NO_JOB,
        **_NOT_WRITER,
        409: {"description": "Not a draft, or 30 jobs are open already"},
        422: {"description": "Missing a description, job type or level, or bad open_days"},
    },
)
async def publish_job(
    job_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    payload: PublishBody,
    limiter: LimiterDep,
) -> JobRead:
    """Open the job for `open_days` (7-90, default 30). After that it shows as expired."""
    await limiter.hit(JOB_PUBLISHES_PER_USER, str(current_user.id))
    return await service.publish_job(session, current_user, job_id, payload)


@router.post(
    "/{job_id}/close",
    response_model=JobRead,
    summary="Close an open job",
    responses={**_UNAUTHORIZED, **_NO_JOB, **_NOT_WRITER, 409: {"description": "Not open"}},
)
async def close_job(job_id: uuid.UUID, current_user: CurrentUser, session: SessionDep) -> JobRead:
    return await service.close_job(session, current_user, job_id)


@router.post(
    "/{job_id}/reopen",
    response_model=JobRead,
    summary="Reopen a closed or expired job",
    responses={
        **_UNAUTHORIZED,
        **_NO_JOB,
        **_NOT_WRITER,
        409: {
            "description": "A draft, already open, the same title and location is open or a "
            "draft already, or 30 jobs are open"
        },
        422: {"description": "Missing a required field, or bad open_days"},
    },
)
async def reopen_job(
    job_id: uuid.UUID, current_user: CurrentUser, session: SessionDep, payload: PublishBody
) -> JobRead:
    """Open it again for `open_days`, with a fresh expiry."""
    return await service.reopen_job(session, current_user, job_id, payload)


@router.delete(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a draft",
    responses={
        **_UNAUTHORIZED,
        **_NO_JOB,
        **_NOT_WRITER,
        409: {"description": "Published jobs are closed, not deleted"},
    },
)
async def delete_job(job_id: uuid.UUID, current_user: CurrentUser, session: SessionDep) -> None:
    await service.delete_job(session, current_user, job_id)


# --- The jobs board (#130, ADR 0026) ---

_NOT_VISIBLE = {404: {"description": "No such job, or not open and not your company's"}}

Limit = Annotated[int, Query(ge=1, le=MAX_BOARD_PAGE)]
Offset = Annotated[int, Query(ge=0)]
Salary = Annotated[int | None, Query(ge=0, le=MAX_SALARY, description="Monthly PKR")]


@board_router.get(
    "",
    response_model=JobCardPage,
    summary="Browse and search open jobs",
    responses={
        **_UNAUTHORIZED,
        422: {"description": "A bad filter, limit or offset"},
        429: {"description": "More than 60 searches a minute"},
    },
)
async def search_jobs(
    current_user: CurrentUser,
    session: SessionDep,
    limiter: LimiterDep,
    q: Annotated[
        str | None,
        Query(max_length=100, description="Part of a title or company name, or a whole skill"),
    ] = None,
    company_id: Annotated[uuid.UUID | None, Query(description="One company's jobs")] = None,
    location: Annotated[str | None, Query(max_length=100, description="Part of a place")] = None,
    work_mode: Annotated[list[WorkMode] | None, Query(description="Any of these")] = None,
    job_type: Annotated[list[JobType] | None, Query(description="Any of these")] = None,
    level: Annotated[list[JobLevel] | None, Query(description="Any of these")] = None,
    salary_min: Salary = None,
    salary_max: Salary = None,
    skills: Annotated[
        list[str] | None,
        Query(max_length=MAX_FILTER_SKILLS, description="Jobs with any of these skills"),
    ] = None,
    sort: Annotated[
        Literal["newest", "best_match"],
        Query(description="best_match puts the jobs that fit you best first"),
    ] = "newest",
    for_you: Annotated[
        bool, Query(description="Only jobs that list a skill you have, best match first")
    ] = False,
    limit: Limit = BOARD_PAGE_SIZE,
    offset: Offset = 0,
) -> JobCardPage:
    """Open jobs, newest first, each with its company and whether you saved
    it. Every filter is optional and they combine; repeat `work_mode`,
    `job_type`, `level` or `skills` to match any of several values. A salary filter keeps only
    jobs whose range overlaps it, so jobs with no salary drop out. `sort` and
    `for_you` rank the newest 300 matching jobs by how well they fit your
    profile (ADR 0029); with no skills on it, nothing can be scored."""
    await limiter.hit(JOB_SEARCH_PER_USER, str(current_user.id))
    query = (q or "").strip()
    search = JobSearch(
        # One letter matches nearly everything and can't use the index.
        q=query if len(query) >= 2 else None,
        company_id=company_id,
        location=(location or "").strip() or None,
        # Sorted and de-duplicated: the same filter is the same query.
        work_modes=sorted(set(work_mode or [])),
        job_types=sorted(set(job_type or [])),
        levels=sorted(set(level or [])),
        salary_min=salary_min,
        salary_max=salary_max,
        skills=sorted({s.strip().lower() for s in skills or [] if s.strip()}),
    )
    return await service.search_board(
        session,
        current_user,
        search,
        limit=limit,
        offset=offset,
        best_match_first=sort == "best_match",
        for_you=for_you,
    )


@board_router.get(
    "/saved",
    response_model=JobCardPage,
    summary="My saved jobs",
    responses=_UNAUTHORIZED,
)
async def list_saved_jobs(
    current_user: CurrentUser,
    session: SessionDep,
    limit: Limit = BOARD_PAGE_SIZE,
    offset: Offset = 0,
) -> JobCardPage:
    """Last saved first. A job that has since closed or expired stays, with that status."""
    return await service.list_saved(session, current_user, limit=limit, offset=offset)


@board_router.post(
    "/ai/salary",
    response_model=SalaryEstimate,
    summary="Estimate the market salary for a job",
    responses={**_UNAUTHORIZED, 429: {"description": "Over the AI limit"}},
)
async def salary_estimate(
    payload: SalaryEstimateRequest,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> SalaryEstimate:
    """Monthly PKR for this title, level and city, estimated by the AI from its
    own knowledge (not live market data), with our own open jobs beside it. An
    answer that makes no sense is dropped."""
    return await service.salary_estimate(session, llm, limiter, current_user, payload)


@board_router.get(
    "/{job_id}",
    response_model=JobDetail,
    summary="Open a job",
    responses={**_UNAUTHORIZED, **_NOT_VISIBLE},
)
async def get_board_job(
    job_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> JobDetail:
    """The full posting and its company. Drafts and closed jobs are only
    visible to that company's team."""
    return await service.get_board_job(session, current_user, job_id)


@board_router.put(
    "/{job_id}/save",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Save a job",
    responses={**_UNAUTHORIZED, 404: {"description": "No such open job"}},
)
async def save_job(job_id: uuid.UUID, current_user: CurrentUser, session: SessionDep) -> None:
    """Saving twice is fine."""
    await service.save_job(session, current_user, job_id)


@board_router.delete(
    "/{job_id}/save",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Unsave a job",
    responses=_UNAUTHORIZED,
)
async def unsave_job(job_id: uuid.UUID, current_user: CurrentUser, session: SessionDep) -> None:
    """Unsaving a job you hadn't saved is fine."""
    await service.unsave_job(session, current_user, job_id)


@board_router.get(
    "/{job_id}/match",
    response_model=JobMatch,
    summary="How well a job fits me, and why",
    responses={
        **_UNAUTHORIZED,
        **_NOT_VISIBLE,
        429: {"description": "Over the AI limit; the score itself is on the job's card"},
    },
)
async def get_job_match(
    job_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> JobMatch:
    """The score (also on the card), the skills you have and lack, and a short AI
    explanation. No score, and no AI call, if you have no skills or the job lists
    none. If the AI is down the score still comes back, with no explanation."""
    return await service.job_match(session, current_user, llm, limiter, job_id)
