"""HTTP layer for the profiles module. URL, validation, response shape - no
business logic and no queries. STANDARDS.md §2.3."""

import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import JSONResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, LimiterDep, LLMDep
from app.core.database import get_session
from app.core.rate_limit import (
    ACCOUNT_DELETE_PER_USER,
    CV_REVIEWS_PER_USER,
    DATA_EXPORTS_PER_USER,
    PROFILE_UPDATES_PER_USER,
    UPLOADS_PER_USER,
)
from app.core.storage import FileStorage, get_file_storage
from app.core.uploads import CONTENT_TYPES
from app.modules.auth.cookies import clear_refresh_cookie

from . import account_data, service
from .schemas import (
    AccountDeletion,
    CvReview,
    ProfilePortfolio,
    ProfileRead,
    ProfileUpdate,
    PublicProfileRead,
)

router = APIRouter(prefix="/profile", tags=["profile"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]
StorageDep = Annotated[FileStorage, Depends(get_file_storage)]

_UNAUTHORIZED = {401: {"description": "Missing, invalid or expired access token"}}
_BAD_FILE = {422: {"description": "Empty, larger than 5 MB, or not an accepted file type"}}


@router.get(
    "/me",
    response_model=ProfileRead,
    summary="Get my profile",
    responses=_UNAUTHORIZED,
)
async def get_my_profile(current_user: CurrentUser, session: SessionDep) -> ProfileRead:
    """Your own profile and onboarding progress; created empty on first read."""
    profile = await service.get_or_create_profile(session, current_user)
    return ProfileRead.model_validate(profile)


@router.get(
    "/me/export",
    summary="Download my data",
    responses=_UNAUTHORIZED,
)
async def export_my_data(
    current_user: CurrentUser, session: SessionDep, limiter: LimiterDep
) -> JSONResponse:
    """Everything Patron holds about you, as one JSON file: account, profile,
    CVs, connections, recommendations and referrals you wrote and received,
    verification records, saved jobs, notifications. No password hash, tokens or
    uploaded files, and no contact details of other people (ADR 0035)."""
    await limiter.hit(DATA_EXPORTS_PER_USER, str(current_user.id))
    profile = await service.get_or_create_profile(session, current_user)
    data = await account_data.export_account(session, current_user, profile)
    stamp = data["exported_at"][:10]
    return JSONResponse(
        data,
        headers={
            "Content-Disposition": f'attachment; filename="patron-data-{stamp}.json"',
            "Cache-Control": "no-store",
        },
    )


@router.delete(
    "/me",
    status_code=204,
    summary="Delete my account",
    responses={
        **_UNAUTHORIZED,
        400: {"description": "The password (or, with no password, the email) does not match"},
    },
)
async def delete_my_account(
    payload: AccountDeletion,
    current_user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    limiter: LimiterDep,
) -> Response:
    """Permanent. Asks for the password again (or your email, if you sign in with
    LinkedIn only). Removes the account and what it holds, including your photo,
    CV and documents, and ends every session. Recommendations and referrals you
    wrote or received go with it. If you own a company, the longest-standing
    recruiter takes it over; with none, the company and its jobs are deleted too."""
    await limiter.hit(ACCOUNT_DELETE_PER_USER, str(current_user.id))
    await account_data.delete_account(
        session, storage, current_user, payload.password, payload.email
    )
    response = Response(status_code=204)
    clear_refresh_cookie(response)
    return response


@router.patch(
    "/me",
    response_model=ProfileRead,
    summary="Update my profile",
    responses={
        **_UNAUTHORIZED,
        422: {
            "description": "Validation failed - e.g. an implausible graduation year, a bad "
            "phone or LinkedIn URL, salary minimum above maximum, an unknown field, or an "
            "onboarding step more than one ahead of the saved step"
        },
    },
)
async def update_my_profile(
    payload: ProfileUpdate, current_user: CurrentUser, session: SessionDep, limiter: LimiterDep
) -> ProfileRead:
    """Change only the fields sent. `onboarding_step` moves back freely but
    forward by one at most, so the wizard can't be skipped."""
    await limiter.hit(PROFILE_UPDATES_PER_USER, str(current_user.id))
    profile = await service.update_profile(session, current_user, payload)
    return ProfileRead.model_validate(profile)


@router.post(
    "/me/onboarding/complete",
    response_model=ProfileRead,
    summary="Finish onboarding",
    responses={**_UNAUTHORIZED, 422: {"description": "Not on the last onboarding step yet"}},
)
async def complete_onboarding(current_user: CurrentUser, session: SessionDep) -> ProfileRead:
    """The "Finish setup" button. After this, sign-in goes to the app instead
    of back into the wizard. Calling it again changes nothing."""
    profile = await service.complete_onboarding(session, current_user)
    return ProfileRead.model_validate(profile)


@router.put(
    "/me/photo",
    response_model=ProfileRead,
    summary="Upload my profile photo",
    responses={**_UNAUTHORIZED, **_BAD_FILE},
)
async def upload_photo(
    current_user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    limiter: LimiterDep,
    file: Annotated[UploadFile, File(description="A JPG or PNG image, up to 5 MB")],
) -> ProfileRead:
    """Replace the profile photo. The type is checked from the file itself,
    not its name. The old photo is deleted."""
    await limiter.hit(UPLOADS_PER_USER, str(current_user.id))
    profile = await service.upload_photo(session, current_user, file, storage)
    return ProfileRead.model_validate(profile)


@router.delete(
    "/me/photo",
    response_model=ProfileRead,
    summary="Remove my profile photo",
    responses=_UNAUTHORIZED,
)
async def remove_photo(
    current_user: CurrentUser, session: SessionDep, storage: StorageDep
) -> ProfileRead:
    profile = await service.remove_photo(session, current_user, storage)
    return ProfileRead.model_validate(profile)


@router.get(
    "/photos/{filename}",
    summary="Get a profile photo",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}, "image/png": {}}}, 404: {}},
)
async def get_photo(filename: str, storage: StorageDep) -> Response:
    """Public, like a LinkedIn profile picture - this is the URL `photo_url`
    points at. File names are random, so they can't be guessed or listed."""
    data, kind = await service.read_photo(storage, filename)
    return Response(
        content=data,
        media_type=CONTENT_TYPES[kind],
        # The name changes whenever the photo does, so it can be cached forever.
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.put(
    "/me/cv",
    response_model=ProfileRead,
    summary="Upload my CV",
    responses={**_UNAUTHORIZED, **_BAD_FILE},
)
async def upload_cv(
    current_user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    limiter: LimiterDep,
    file: Annotated[UploadFile, File(description="A PDF or DOCX file, up to 5 MB")],
) -> ProfileRead:
    """Replace the CV. The type is checked from the file itself, not its name.
    The old CV is deleted."""
    await limiter.hit(UPLOADS_PER_USER, str(current_user.id))
    profile = await service.upload_cv(session, current_user, file, storage)
    return ProfileRead.model_validate(profile)


@router.post(
    "/me/cv/review",
    response_model=CvReview,
    summary="Get AI feedback on my CV",
    responses={
        **_UNAUTHORIZED,
        404: {"description": "No CV uploaded"},
        422: {"description": "Not a PDF, past the page limit, or no text could be read from it"},
        429: {"description": "Over 20 reviews this hour, or over the AI limit"},
        503: {"description": "AI is unavailable right now"},
    },
)
async def review_cv(
    current_user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    llm: LLMDep,
    limiter: LimiterDep,
) -> CvReview:
    """Weak sections, missing keywords, formatting issues and an ATS score for
    the candidate's own uploaded CV, plus skills it suggests adding to their
    profile. Cached per CV; nothing is added to the profile until they
    confirm."""
    await limiter.hit(CV_REVIEWS_PER_USER, str(current_user.id))
    return await service.review_cv(session, llm, limiter, current_user, storage)


@router.delete(
    "/me/cv",
    response_model=ProfileRead,
    summary="Remove my CV",
    responses=_UNAUTHORIZED,
)
async def remove_cv(
    current_user: CurrentUser, session: SessionDep, storage: StorageDep
) -> ProfileRead:
    profile = await service.remove_cv(session, current_user, storage)
    return ProfileRead.model_validate(profile)


@router.get(
    "/me/cv",
    summary="Download my CV",
    response_class=Response,
    responses={**_UNAUTHORIZED, 404: {"description": "No CV uploaded"}},
)
async def download_cv(
    current_user: CurrentUser, session: SessionDep, storage: StorageDep
) -> Response:
    """Your own CV only. Nobody else can read it through this endpoint."""
    data, kind, filename = await service.read_own_cv(session, current_user, storage)
    return Response(
        content=data,
        media_type=CONTENT_TYPES[kind],
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            "Cache-Control": "private, no-store",
        },
    )


# Declared last: "/{user_id}" would otherwise also match "/me".
@router.get(
    "/{user_id}",
    response_model=PublicProfileRead,
    summary="Get someone's public profile",
    responses={
        **_UNAUTHORIZED,
        404: {"description": "No such user, or the account is deactivated"},
    },
)
async def get_public_profile(
    user_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> PublicProfileRead:
    """What any signed-in user may see about another - never phone, CV, salary
    or preferences."""
    return await service.get_public_profile(session, user_id)


@router.get(
    "/{user_id}/portfolio",
    response_model=ProfilePortfolio,
    summary="The CV sections on a profile",
    responses={**_UNAUTHORIZED, 404: {"description": "No such user, or deactivated"}},
)
async def get_portfolio(
    user_id: uuid.UUID, current_user: CurrentUser, session: SessionDep
) -> ProfilePortfolio:
    """Experience, education, projects, certificates, languages and the
    person's own sections from their default CV. Others get them only when the
    owner turned "show on my profile" on."""
    return await service.get_portfolio(session, current_user, user_id)
