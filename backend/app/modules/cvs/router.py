"""HTTP layer for CVs (Module 2, ADR 0030). URL, validation, response shape - no
business logic and no queries. STANDARDS.md §2.3."""

import uuid

from fastapi import APIRouter, status
from fastapi.responses import Response

from app.api.deps import CurrentUser, LimiterDep, LLMDep, SessionDep

from . import service
from .schemas import (
    BulletRewrite,
    CvAtsReport,
    CvBuildRequest,
    CvBuildResult,
    CvCreate,
    CvList,
    CvRead,
    CvSave,
    CvTailoring,
    CvUpdate,
    CvWriteRequest,
    CvWriteResult,
    ImproveRequest,
    SummaryRewrite,
    TailorRequest,
)

router = APIRouter(prefix="/cvs", tags=["cvs"])

_UNAUTHORIZED = {401: {"description": "Missing, invalid or expired access token"}}
_NOT_YOURS = {404: {"description": "No such CV, or it isn't yours"}}


@router.get("", response_model=CvList, summary="My CVs", responses=_UNAUTHORIZED)
async def list_cvs(current_user: CurrentUser, session: SessionDep) -> CvList:
    """Names, templates and dates, most recently edited first. No content."""
    return await service.list_cvs(session, current_user.id)


@router.post(
    "",
    response_model=CvRead,
    status_code=status.HTTP_201_CREATED,
    summary="Start a CV, from the profile or blank",
    responses={**_UNAUTHORIZED, 422: {"description": "Invalid input, or already 5 CVs"}},
)
async def create_cv(payload: CvCreate, current_user: CurrentUser, session: SessionDep) -> CvRead:
    return await service.create_cv(session, current_user, payload)


@router.get(
    "/{cv_id}", response_model=CvRead, summary="One CV", responses={**_UNAUTHORIZED, **_NOT_YOURS}
)
async def get_cv(cv_id: uuid.UUID, current_user: CurrentUser, session: SessionDep) -> CvRead:
    return await service.get_cv(session, current_user.id, cv_id)


@router.put(
    "/{cv_id}",
    response_model=CvRead,
    summary="Save a CV's content",
    responses={
        **_UNAUTHORIZED,
        **_NOT_YOURS,
        409: {"description": "Changed elsewhere: `current` holds the saved copy"},
        429: {"description": "Saving too often"},
    },
)
async def save_cv(
    cv_id: uuid.UUID,
    payload: CvSave,
    current_user: CurrentUser,
    session: SessionDep,
    limiter: LimiterDep,
) -> CvRead:
    """Send the whole content and the `version` you started from."""
    return await service.save_cv(session, limiter, current_user.id, cv_id, payload)


@router.patch(
    "/{cv_id}",
    response_model=CvRead,
    summary="Rename, change template or make default",
    responses={**_UNAUTHORIZED, **_NOT_YOURS},
)
async def update_cv(
    cv_id: uuid.UUID, payload: CvUpdate, current_user: CurrentUser, session: SessionDep
) -> CvRead:
    return await service.update_cv(session, current_user.id, cv_id, payload)


@router.post(
    "/{cv_id}/duplicate",
    response_model=CvRead,
    status_code=status.HTTP_201_CREATED,
    summary="Copy a CV",
    responses={**_UNAUTHORIZED, **_NOT_YOURS, 422: {"description": "Already 5 CVs"}},
)
async def duplicate_cv(cv_id: uuid.UUID, current_user: CurrentUser, session: SessionDep) -> CvRead:
    return await service.duplicate_cv(session, current_user.id, cv_id)


@router.get(
    "/{cv_id}/pdf",
    summary="Download a CV as a PDF",
    response_class=Response,
    responses={
        **_UNAUTHORIZED,
        **_NOT_YOURS,
        200: {"content": {"application/pdf": {}}, "description": "The PDF"},
        422: {"description": "Longer than 3 pages"},
        429: {"description": "Over 20 PDFs this hour"},
    },
)
async def download_cv_pdf(
    cv_id: uuid.UUID, current_user: CurrentUser, session: SessionDep, limiter: LimiterDep
) -> Response:
    file_name, pdf = await service.cv_pdf(session, limiter, current_user.id, cv_id)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{file_name}"',
            # Personal data: never kept by a browser or proxy cache.
            "Cache-Control": "private, no-store",
        },
    )


@router.get(
    "/{cv_id}/ats",
    response_model=CvAtsReport,
    summary="ATS report for a CV",
    responses={**_UNAUTHORIZED, **_NOT_YOURS, 429: {"description": "Too many checks"}},
)
async def cv_ats_report(
    cv_id: uuid.UUID, current_user: CurrentUser, session: SessionDep, limiter: LimiterDep
) -> CvAtsReport:
    """A score from 0 to 100 and, for each rule, the points and how to get the
    rest: summary, experience, strong verbs, measurable results, skills,
    education, contact details and length. The rules read what the CV says, not
    only that a section is there. No AI."""
    return await service.ats_report(session, limiter, current_user.id, cv_id)


_AI = {
    **_UNAUTHORIZED,
    **_NOT_YOURS,
    429: {"description": "Over the AI limit (30 an hour)"},
    503: {"description": "AI is unavailable right now (`ai_unavailable`)"},
}


@router.post(
    "/{cv_id}/ai/improve",
    response_model=SummaryRewrite | BulletRewrite,
    summary="Rewrite the summary or a bullet with AI",
    responses=_AI,
)
async def improve_text(
    cv_id: uuid.UUID,
    payload: ImproveRequest,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> SummaryRewrite | BulletRewrite:
    """Nothing is saved: the editor shows the rewrite and the user decides."""
    return await service.improve_text(session, llm, limiter, current_user.id, cv_id, payload)


@router.post(
    "/{cv_id}/ai/write",
    response_model=CvWriteResult,
    summary="Write the whole CV with AI",
    responses=_AI,
)
async def write_cv(
    cv_id: uuid.UUID,
    payload: CvWriteRequest,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> CvWriteResult:
    """A summary and better bullets for every job and project, plus up to five
    questions whose answers would make it stronger; send the answers back to
    write again. Numbers the CV and answers never gave are removed. Nothing is
    saved: the editor shows each change and the user decides."""
    return await service.write_cv(session, llm, limiter, current_user, cv_id, payload)


@router.post(
    "/{cv_id}/ai/build",
    response_model=CvBuildResult,
    summary="Build CV content from my own words",
    responses=_AI,
)
async def build_cv(
    cv_id: uuid.UUID,
    payload: CvBuildRequest,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> CvBuildResult:
    """Jobs, projects, bullets, skills and a summary from a few lines about what
    you have done. Employers, tools, numbers and dates you did not write are
    dropped. Nothing is saved: the editor shows it and you decide."""
    return await service.build_cv(session, llm, limiter, current_user, cv_id, payload)


@router.post(
    "/{cv_id}/ai/tailor",
    response_model=CvTailoring,
    summary="Suggest changes to fit a job",
    responses={**_AI, 404: {"description": "No such CV, or no such open job"}},
)
async def tailor_cv(
    cv_id: uuid.UUID,
    payload: TailorRequest,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> CvTailoring:
    """The match score for this CV and job, and the AI's suggestions."""
    return await service.tailor_cv(session, llm, limiter, current_user, cv_id, payload)


@router.delete(
    "/{cv_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a CV",
    responses={**_UNAUTHORIZED, **_NOT_YOURS},
)
async def delete_cv(cv_id: uuid.UUID, current_user: CurrentUser, session: SessionDep) -> Response:
    await service.delete_cv(session, current_user.id, cv_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
