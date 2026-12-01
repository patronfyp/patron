"""HTTP layer for recommendations (Module 5, ADR 0028). URL, validation,
response shape - no business logic and no queries. STANDARDS.md §2.3."""

import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response

from app.api.deps import CurrentUser, LimiterDep, LLMDep, SessionDep
from app.core.email import EmailSender, get_email_sender
from app.core.rate_limit import RECOMMENDATION_REQUESTS_PER_USER
from app.core.storage import FileStorage, get_file_storage
from app.core.uploads import CONTENT_TYPES

from . import service
from .schemas import (
    RecommendationDecline,
    RecommendationDraft,
    RecommendationListParams,
    RecommendationPage,
    RecommendationRead,
    RecommendationRequestCreate,
    RecommendationSubmit,
)

router = APIRouter(prefix="/recommendations", tags=["recommendations"])

StorageDep = Annotated[FileStorage, Depends(get_file_storage)]
SenderDep = Annotated[EmailSender, Depends(get_email_sender)]

_UNAUTHORIZED = {401: {"description": "Missing, invalid or expired access token"}}
_NOT_YOURS = {404: {"description": "No such recommendation, or you aren't part of it"}}
_ANSWER = {
    **_UNAUTHORIZED,
    **_NOT_YOURS,
    409: {"description": "Already answered, expired, or the job has closed"},
}


@router.post(
    "/requests",
    response_model=RecommendationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Ask a connection for a recommendation",
    responses={
        **_UNAUTHORIZED,
        404: {"description": "No such user, or no such open job"},
        409: {"description": "Already asked for this job, or they declined before"},
        422: {"description": "Yourself, or not one of your connections"},
        429: {"description": "Over 20 requests today"},
    },
)
async def request_recommendation(
    payload: RecommendationRequestCreate,
    current_user: CurrentUser,
    session: SessionDep,
    sender: SenderDep,
    limiter: LimiterDep,
) -> RecommendationRead:
    """For an open job, from one of your connections (5A.1-5A.2). They get a
    notification and an email. The request lapses after 7 days without an
    answer. At most 20 requests a day."""
    await limiter.hit(RECOMMENDATION_REQUESTS_PER_USER, str(current_user.id))
    return await service.request_recommendation(session, current_user, payload, sender)


@router.get(
    "",
    response_model=RecommendationPage,
    summary="List my recommendations",
    responses={**_UNAUTHORIZED, 422: {"description": "`as` missing, or a bad status or page"}},
)
async def list_recommendations(
    current_user: CurrentUser,
    session: SessionDep,
    params: Annotated[RecommendationListParams, Query()],
) -> RecommendationPage:
    """`as=candidate`: about me. `as=endorser`: the ones I'm asked to write.
    Newest first, 20 at a time (at most 50), optionally by `status`."""
    return await service.list_recommendations(session, current_user, params)


@router.get(
    "/{endorsement_id}",
    response_model=RecommendationRead,
    summary="One of my recommendations",
    responses={**_UNAUTHORIZED, **_NOT_YOURS},
)
async def get_recommendation(
    endorsement_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> RecommendationRead:
    return await service.get_recommendation(session, current_user, endorsement_id)


@router.get(
    "/{endorsement_id}/cv",
    summary="The candidate's CV, while I review their request",
    response_class=Response,
    responses={
        **_UNAUTHORIZED,
        404: {"description": "Not your request to answer, or no CV uploaded"},
        409: {"description": "Already answered or expired"},
    },
)
async def download_candidate_cv(
    endorsement_id: uuid.UUID, current_user: CurrentUser, session: SessionDep, storage: StorageDep
) -> Response:
    """Only the endorser, and only while the request waits for an answer (5A.4)."""
    data, kind, filename = await service.read_candidate_cv(
        session, current_user, endorsement_id, storage
    )
    return Response(
        content=data,
        media_type=CONTENT_TYPES[kind],
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            "Cache-Control": "private, no-store",
        },
    )


@router.post(
    "/{endorsement_id}/ai/draft",
    response_model=RecommendationDraft,
    summary="Draft a recommendation with AI",
    responses={
        **_UNAUTHORIZED,
        **_NOT_YOURS,
        409: {"description": "Already answered, expired, or the job has closed"},
        429: {"description": "Over the AI limit"},
        503: {"description": "AI is unavailable right now"},
    },
)
async def draft_recommendation(
    endorsement_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> RecommendationDraft:
    """From the candidate's profile (no contact details) and the job's
    requirements. The endorser only, while it still waits for an answer
    (5A.4). They edit it before submitting - nothing here is submitted."""
    return await service.draft_recommendation(session, current_user, llm, limiter, endorsement_id)


@router.post(
    "/{endorsement_id}/submit",
    response_model=RecommendationRead,
    summary="Write and submit the recommendation",
    responses={**_ANSWER, 422: {"description": "Under 50 or over 3000 characters"}},
)
async def submit_recommendation(
    endorsement_id: uuid.UUID,
    payload: RecommendationSubmit,
    current_user: CurrentUser,
    session: SessionDep,
) -> RecommendationRead:
    """The endorser only (5A.5)."""
    return await service.submit_recommendation(session, current_user, endorsement_id, payload)


@router.post(
    "/{endorsement_id}/decline",
    response_model=RecommendationRead,
    summary="Decline the request",
    responses=_ANSWER,
)
async def decline_recommendation(
    endorsement_id: uuid.UUID,
    payload: RecommendationDecline,
    current_user: CurrentUser,
    session: SessionDep,
) -> RecommendationRead:
    """The endorser only (5A.6). The reason, if any, is never shown to the
    candidate. They can't ask you again for this job."""
    return await service.decline_recommendation(session, current_user, endorsement_id, payload)


@router.post(
    "/{endorsement_id}/withdraw",
    response_model=RecommendationRead,
    summary="Withdraw it",
    responses={
        **_UNAUTHORIZED,
        **_NOT_YOURS,
        409: {"description": "Not live: declined, withdrawn or expired"},
    },
)
async def withdraw_recommendation(
    endorsement_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> RecommendationRead:
    """Either side, while it is asked or submitted (5C.5)."""
    return await service.withdraw_recommendation(session, current_user, endorsement_id)
