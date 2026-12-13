"""HTTP layer for recommendations (Module 5, ADR 0028) and employee
referrals (Module 6, ADR 0032). URL, validation, response shape - no business
logic and no queries. STANDARDS.md §2.3."""

import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response

from app.api.deps import CurrentUser, LimiterDep, LLMDep, SessionDep
from app.core.email import EmailSender, get_email_sender
from app.core.rate_limit import (
    RECOMMENDATION_REQUESTS_PER_USER,
    RECOMMENDATIONS_OFFERED_PER_USER,
    REFERRAL_REQUESTS_PER_USER,
    REFERRALS_OFFERED_PER_USER,
)
from app.core.storage import FileStorage, get_file_storage
from app.core.uploads import CONTENT_TYPES, FileKind

from . import service
from .kinds import REFERRAL
from .schemas import (
    ProfileTrust,
    RecommendationDecline,
    RecommendationDraft,
    RecommendationListParams,
    RecommendationOffer,
    RecommendationPage,
    RecommendationRead,
    RecommendationRequestCreate,
    RecommendationSubmit,
    RecommenderReasons,
    RecommenderSuggestionPage,
    ReferralOptions,
    RequestNoteDraft,
    RequestNoteDraftRequest,
    ShowOnProfile,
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


def _file(data: bytes, kind: FileKind, filename: str) -> Response:
    return Response(
        content=data,
        media_type=CONTENT_TYPES[kind],
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            "Cache-Control": "private, no-store",
        },
    )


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


@router.post(
    "",
    response_model=RecommendationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Recommend a connection for a job",
    responses={
        **_UNAUTHORIZED,
        404: {"description": "No such user, or no such open job"},
        409: {"description": "Already one between you for this job, or they declined before"},
        422: {"description": "Yourself, not a connection, or under 50 / over 3000 characters"},
        429: {"description": "Over 20 today"},
    },
)
async def recommend_someone(
    payload: RecommendationOffer,
    current_user: CurrentUser,
    session: SessionDep,
    sender: SenderDep,
    limiter: LimiterDep,
) -> RecommendationRead:
    """Unasked, for an open job (5B.1-5B.3). It waits for their consent and
    reaches the company only if they accept (5B.4). They get a notification
    and an email; it lapses after 7 days without an answer."""
    await limiter.hit(RECOMMENDATIONS_OFFERED_PER_USER, str(current_user.id))
    return await service.recommend_someone(session, current_user, payload, sender)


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
    "/suggestions",
    response_model=RecommenderSuggestionPage,
    summary="Who to ask for a recommendation",
    responses={**_UNAUTHORIZED, 404: {"description": "No such open job"}},
)
async def suggest_recommenders(
    job_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=100, description="Part of a name")] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 50,
) -> RecommenderSuggestionPage:
    """Your connections for this open job, the likeliest recommenders first:
    each with a `best_fit` tag for the best few and the plain-words `reasons`
    behind the order (verified employer or university in common, the job's
    skills on their profile, a similar job title). Worked out by fixed rules,
    not AI (ADR 0029)."""
    return await service.suggest_recommenders(
        session, current_user, job_id, query=(q or "").strip() or None, limit=limit
    )


@router.post(
    "/suggestions/explain",
    response_model=RecommenderReasons,
    summary="Why these connections fit, in the AI's words",
    responses={
        **_UNAUTHORIZED,
        404: {"description": "No such open job"},
        429: {"description": "Over the AI limit"},
        503: {"description": "AI is unavailable right now"},
    },
)
async def explain_recommenders(
    job_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> RecommenderReasons:
    """One sentence for each of the best-fit connections from `/suggestions`
    (at most three), written by the AI from the facts the rules found. The
    order and the tags never depend on it: a failure only means the plain
    reasons stay. Answers are cached, so the same list costs no further call."""
    return await service.explain_recommenders(session, current_user, llm, limiter, job_id)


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
        429: {"description": "Over 20 CV PDFs this hour"},
    },
)
async def download_candidate_cv(
    endorsement_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    limiter: LimiterDep,
) -> Response:
    """Only the endorser, and only while the request waits for an answer (5A.4).
    The CV Builder CV the candidate attached, as a PDF, else their uploaded CV."""
    data, kind, filename = await service.read_candidate_cv(
        session, current_user, endorsement_id, storage, limiter
    )
    return _file(data, kind, filename)


@router.post(
    "/requests/ai/note",
    response_model=RequestNoteDraft,
    summary="Draft the note for a recommendation request",
    responses={
        **_UNAUTHORIZED,
        422: {"description": "You could not send this request"},
        429: {"description": "Over the AI limit"},
        503: {"description": "AI is unavailable right now"},
    },
)
async def draft_request_note(
    payload: RequestNoteDraftRequest,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> RequestNoteDraft:
    """A short note from your profile and the job, for you to edit. Nothing is sent."""
    return await service.draft_request_note(session, current_user, llm, limiter, payload)


@router.get(
    "/about/{user_id}",
    response_model=ProfileTrust,
    summary="Why to trust the person on a profile",
    responses={**_UNAUTHORIZED, 404: {"description": "No such user"}},
)
async def profile_trust(
    user_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> ProfileTrust:
    """Recommendation, referral and connection counts, the recommendations they
    chose to show, what they are open to and what you have in common."""
    return await service.profile_trust(session, current_user, user_id)


@router.put(
    "/{endorsement_id}/profile",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Show or hide a recommendation on my profile",
    responses={
        **_UNAUTHORIZED,
        **_NOT_YOURS,
        409: {"description": "Not a submitted recommendation"},
    },
)
async def show_on_profile(
    endorsement_id: uuid.UUID,
    payload: ShowOnProfile,
    current_user: CurrentUser,
    session: SessionDep,
) -> None:
    await service.show_on_profile(session, current_user, endorsement_id, payload.show)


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
    "/{endorsement_id}/accept",
    response_model=RecommendationRead,
    summary="Agree to be put forward",
    responses=_ANSWER,
)
async def accept_recommendation(
    endorsement_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> RecommendationRead:
    """The candidate only, while it waits for their consent (5B.4). It is
    then sent to the company (5B.5)."""
    return await service.accept_recommendation(session, current_user, endorsement_id)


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
    """Whoever it waits on: the endorser to a request (5A.6), or the
    candidate to being put forward (5B.4). The reason, if any, is only ever
    shown to you. Final for this pair and job."""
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
    """Either side, while it waits for an answer or is submitted (5C.5)."""
    return await service.withdraw_recommendation(session, current_user, endorsement_id)


# --- employee referrals (Module 6, ADR 0032) -----------------------------------
# The same flow as recommendations, for someone who works at the hiring company.
# A referral is only reachable here, and a recommendation only above.

referrals_router = APIRouter(prefix="/referrals", tags=["referrals"])

_NOT_MY_REFERRAL = {404: {"description": "No such referral, or you aren't part of it"}}
_REFERRAL_ANSWER = {
    **_UNAUTHORIZED,
    **_NOT_MY_REFERRAL,
    409: {
        "description": "Already answered or expired, the job closed, the monthly limit "
        "is reached, or it can no longer be sent"
    },
}


@referrals_router.get(
    "/options",
    response_model=ReferralOptions,
    summary="Who can refer for a job",
    responses={**_UNAUTHORIZED, 404: {"description": "No such open job"}},
)
async def referral_options(
    job_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> ReferralOptions:
    """`referrers`: your connections who can refer you (at most 50).
    `can_refer`: whether you can refer others to this job. Both are empty/false
    when the company doesn't take referrals."""
    return await service.referral_options(session, current_user, job_id)


@referrals_router.post(
    "/options/explain",
    response_model=RecommenderReasons,
    summary="Why these referrers fit, in the AI's words",
    responses={
        **_UNAUTHORIZED,
        404: {"description": "No such open job"},
        429: {"description": "Over the AI limit"},
        503: {"description": "AI is unavailable right now"},
    },
)
async def explain_referrers(
    job_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> RecommenderReasons:
    """One sentence for each of the best-fit `referrers` from `/options` (at
    most three), written by the AI from the facts the rules found. The order
    and the tags never depend on it. Answers are cached."""
    return await service.explain_referrers(session, current_user, llm, limiter, job_id)


@referrals_router.post(
    "/requests",
    response_model=RecommendationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Ask a connection for a referral",
    responses={
        **_UNAUTHORIZED,
        404: {"description": "No such user, or no such open job"},
        409: {"description": "Already asked for this job, or they declined before"},
        422: {"description": "Not a connection, they can't refer for this job, or yourself"},
        429: {"description": "Over 20 requests today"},
    },
)
async def request_referral(
    payload: RecommendationRequestCreate,
    current_user: CurrentUser,
    session: SessionDep,
    sender: SenderDep,
    limiter: LimiterDep,
) -> RecommendationRead:
    """From a connection with a verified work email on the hiring company's
    domain (6.2). They get a notification and an email; it lapses after 7 days."""
    await limiter.hit(REFERRAL_REQUESTS_PER_USER, str(current_user.id))
    return await service.request_recommendation(session, current_user, payload, sender, REFERRAL)


@referrals_router.post(
    "",
    response_model=RecommendationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Refer a connection for a job at my company",
    responses={
        **_UNAUTHORIZED,
        404: {"description": "No such user, or no such open job"},
        409: {"description": "Already one for this job, declined before, or monthly limit"},
        422: {"description": "You can't refer for this job, not a connection, or bad length"},
        429: {"description": "Over 20 today"},
    },
)
async def refer_someone(
    payload: RecommendationOffer,
    current_user: CurrentUser,
    session: SessionDep,
    sender: SenderDep,
    limiter: LimiterDep,
) -> RecommendationRead:
    """Unasked (6.3). It counts toward your monthly limit now, and reaches the
    company only if the candidate accepts."""
    await limiter.hit(REFERRALS_OFFERED_PER_USER, str(current_user.id))
    return await service.recommend_someone(session, current_user, payload, sender, REFERRAL)


@referrals_router.get(
    "",
    response_model=RecommendationPage,
    summary="List my referrals",
    responses={**_UNAUTHORIZED, 422: {"description": "`as` missing, or a bad status or page"}},
)
async def list_referrals(
    current_user: CurrentUser,
    session: SessionDep,
    params: Annotated[RecommendationListParams, Query()],
) -> RecommendationPage:
    """`as=candidate`: about me. `as=endorser`: the ones I'm asked for or gave."""
    return await service.list_recommendations(session, current_user, params, REFERRAL)


@referrals_router.get(
    "/{endorsement_id}",
    response_model=RecommendationRead,
    summary="One of my referrals",
    responses={**_UNAUTHORIZED, **_NOT_MY_REFERRAL},
)
async def get_referral(
    endorsement_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> RecommendationRead:
    return await service.get_recommendation(session, current_user, endorsement_id, REFERRAL)


@referrals_router.get(
    "/{endorsement_id}/cv",
    summary="The candidate's CV, while I review their request",
    response_class=Response,
    responses={
        **_UNAUTHORIZED,
        404: {"description": "Not your request to answer, or no CV uploaded"},
        409: {"description": "Already answered or expired"},
        429: {"description": "Over 20 CV PDFs this hour"},
    },
)
async def download_referral_cv(
    endorsement_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    limiter: LimiterDep,
) -> Response:
    data, kind, filename = await service.read_candidate_cv(
        session, current_user, endorsement_id, storage, limiter, REFERRAL
    )
    return _file(data, kind, filename)


@referrals_router.post(
    "/requests/ai/note",
    response_model=RequestNoteDraft,
    summary="Draft the note for a referral request",
    responses={
        **_UNAUTHORIZED,
        422: {"description": "You could not send this request"},
        429: {"description": "Over the AI limit"},
        503: {"description": "AI is unavailable right now"},
    },
)
async def draft_referral_note(
    payload: RequestNoteDraftRequest,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> RequestNoteDraft:
    """A short note from your profile and the job, for you to edit. Nothing is sent."""
    return await service.draft_request_note(session, current_user, llm, limiter, payload, REFERRAL)


@referrals_router.post(
    "/{endorsement_id}/ai/draft",
    response_model=RecommendationDraft,
    summary="Draft the referral with AI",
    responses={
        **_REFERRAL_ANSWER,
        429: {"description": "Over the AI limit"},
        503: {"description": "AI is unavailable right now"},
    },
)
async def draft_referral(
    endorsement_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> RecommendationDraft:
    return await service.draft_recommendation(
        session, current_user, llm, limiter, endorsement_id, REFERRAL
    )


@referrals_router.post(
    "/{endorsement_id}/submit",
    response_model=RecommendationRead,
    summary="Write and submit the referral",
    responses={
        **_REFERRAL_ANSWER,
        422: {"description": "Bad length, or you can no longer refer for this job"},
    },
)
async def submit_referral(
    endorsement_id: uuid.UUID,
    payload: RecommendationSubmit,
    current_user: CurrentUser,
    session: SessionDep,
) -> RecommendationRead:
    """The referrer only. It gets a reference code (6.6) and counts toward
    their monthly limit."""
    return await service.submit_recommendation(
        session, current_user, endorsement_id, payload, REFERRAL
    )


@referrals_router.post(
    "/{endorsement_id}/accept",
    response_model=RecommendationRead,
    summary="Agree to be referred",
    responses=_REFERRAL_ANSWER,
)
async def accept_referral(
    endorsement_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> RecommendationRead:
    return await service.accept_recommendation(session, current_user, endorsement_id, REFERRAL)


@referrals_router.post(
    "/{endorsement_id}/decline",
    response_model=RecommendationRead,
    summary="Decline",
    responses=_REFERRAL_ANSWER,
)
async def decline_referral(
    endorsement_id: uuid.UUID,
    payload: RecommendationDecline,
    current_user: CurrentUser,
    session: SessionDep,
) -> RecommendationRead:
    return await service.decline_recommendation(
        session, current_user, endorsement_id, payload, REFERRAL
    )


@referrals_router.post(
    "/{endorsement_id}/withdraw",
    response_model=RecommendationRead,
    summary="Withdraw the referral",
    responses={
        **_UNAUTHORIZED,
        **_NOT_MY_REFERRAL,
        409: {"description": "Not live: declined, withdrawn or expired"},
    },
)
async def withdraw_referral(
    endorsement_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> RecommendationRead:
    return await service.withdraw_recommendation(session, current_user, endorsement_id, REFERRAL)
