"""HTTP layer for the verification module. URL, validation, response shape - no
business logic and no queries. STANDARDS.md §2.3."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, LimiterDep
from app.core.database import get_session
from app.core.email import EmailSender, get_email_sender
from app.core.rate_limit import UPLOADS_PER_USER, VERIFICATION_SEND_PER_USER
from app.core.storage import FileStorage, get_file_storage

from . import service
from .models import VerificationKind
from .schemas import (
    ConfirmCodeRequest,
    DocumentRead,
    SendCodeRequest,
    SendCodeResponse,
    VerificationRead,
    VerificationStatus,
)

router = APIRouter(prefix="/verification", tags=["verification"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]
SenderDep = Annotated[EmailSender, Depends(get_email_sender)]
StorageDep = Annotated[FileStorage, Depends(get_file_storage)]


@router.get(
    "/me",
    response_model=VerificationStatus,
    summary="What I have verified so far",
    responses={401: {"description": "Missing, invalid or expired access token"}},
)
async def get_my_status(current_user: CurrentUser, session: SessionDep) -> VerificationStatus:
    """Whether the sign-up email is verified, the latest verified university
    and work email, and every uploaded document with its review status."""
    return await service.get_status(session, current_user)


@router.post(
    "/documents",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a verification document",
    responses={
        401: {"description": "Missing, invalid or expired access token"},
        422: {
            "description": "kind is account, or the file is empty, over 5 MB, "
            "or not a PDF, JPG or PNG"
        },
    },
)
async def upload_document(
    current_user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    limiter: LimiterDep,
    kind: Annotated[VerificationKind, Form(description="university or employer")],
    file: Annotated[UploadFile, File(description="A PDF, JPG or PNG, up to 5 MB")],
) -> DocumentRead:
    """Upload a transcript, degree or employment letter, stored as pending
    until a person reviews it (Module 13)."""
    await limiter.hit(UPLOADS_PER_USER, str(current_user.id))
    row = await service.upload_document(session, current_user, kind, file, storage)
    return DocumentRead.model_validate(row)


@router.post(
    "/email/send",
    response_model=SendCodeResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Email a 6-digit verification code",
    responses={
        401: {"description": "Missing, invalid or expired access token"},
        422: {
            "description": "Not a valid address for this kind - wrong university domain, "
            "university not verifiable by email, or a personal address used as a work email"
        },
        429: {
            "description": "A code was sent to this address less than 60 seconds ago, "
            "or more than 10 codes were asked for in an hour"
        },
        503: {"description": "The email provider refused or failed; nothing was sent, retry"},
    },
)
async def send_code(
    payload: SendCodeRequest,
    current_user: CurrentUser,
    session: SessionDep,
    sender: SenderDep,
    limiter: LimiterDep,
) -> SendCodeResponse:
    """Email a code to the sign-up, university or work address (`kind`).

    A university address must match the university on the profile - save it first.
    """
    await limiter.hit(VERIFICATION_SEND_PER_USER, str(current_user.id))
    await service.send_code(session, current_user, payload.email, payload.kind, sender)
    return SendCodeResponse(
        email=payload.email.lower(),
        kind=payload.kind,
        expires_in_seconds=int(service.CODE_TTL.total_seconds()),
        resend_after_seconds=int(service.RESEND_COOLDOWN.total_seconds()),
    )


@router.post(
    "/email/confirm",
    response_model=VerificationRead,
    summary="Confirm an email with the code it was sent",
    responses={
        400: {"description": "Code is wrong, expired, already used, or locked after 5 wrong tries"},
        401: {"description": "Missing, invalid or expired access token"},
        422: {"description": "Code is not exactly 6 digits, or an unknown field was sent"},
    },
)
async def confirm_code(
    payload: ConfirmCodeRequest, current_user: CurrentUser, session: SessionDep
) -> VerificationRead:
    """Verify the email if the code matches. Every failure is the same 400."""
    row = await service.confirm_code(
        session, current_user, payload.email, payload.kind, payload.code
    )
    return VerificationRead.model_validate(row)
