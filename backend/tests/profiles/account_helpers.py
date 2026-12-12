"""Steps shared by the account deletion and export tests (#224)."""

import uuid

from httpx import AsyncClient
from sqlalchemy import select, update

from app.core.database import SessionLocal
from app.modules.auth.models import User

PROFILE_URL = "/api/v1/profile/me"
EXPORT_URL = f"{PROFILE_URL}/export"
PHOTO_URL = f"{PROFILE_URL}/photo"
CV_URL = f"{PROFILE_URL}/cv"
DOCUMENTS_URL = "/api/v1/verification/documents"
COMPANY_ME_URL = "/api/v1/companies/me"
LOGO_URL = "/api/v1/companies/me/logo"
PASSWORD = "secret123"

PNG = b"\x89PNG\r\n\x1a\n" + b"rest-of-image"
PDF = b"%PDF-1.7\n" + b"rest-of-document"


async def delete_account(client: AsyncClient, headers: dict, **body):
    return await client.request("DELETE", PROFILE_URL, headers=headers, json=body)


async def user_row(user_id: str) -> User | None:
    async with SessionLocal() as session:
        return await session.scalar(select(User).where(User.id == uuid.UUID(user_id)))


async def make_passwordless(user_id: str) -> None:
    """As a LinkedIn-only account is: no password."""
    async with SessionLocal() as session:
        await session.execute(
            update(User).where(User.id == uuid.UUID(user_id)).values(password=None)
        )
        await session.commit()


async def upload_everything(client: AsyncClient, headers: dict) -> None:
    """A photo, an uploaded CV and a verification document."""
    await client.put(PHOTO_URL, headers=headers, files={"file": ("me.png", PNG, "image/png")})
    await client.put(CV_URL, headers=headers, files={"file": ("cv.pdf", PDF, "application/pdf")})
    await client.post(
        DOCUMENTS_URL,
        headers=headers,
        data={"kind": "university"},
        files={"file": ("transcript.pdf", PDF, "application/pdf")},
    )
