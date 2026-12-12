"""Leaving Patron and taking your data with you (#224, ADR 0035). The rules
live here: what is asked first, what happens to a company, what is exported."""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError
from app.core.security import verify_password
from app.core.storage import FileStorage
from app.modules.auth.models import User
from app.modules.companies import repository as companies_repository
from app.modules.companies.models import MemberRole

from . import repository
from .schemas import ProfileRead

logger = logging.getLogger(__name__)

_WRONG = "That does not match. Nothing was deleted."


def confirm_identity(user: User, password: str | None, email: str | None) -> None:
    """A signed-in session is not enough to destroy an account: whoever holds a
    stolen access token must not be able to do it. With a password, send it;
    with none (LinkedIn only), type your own email."""
    if user.password is not None:
        if not password or not verify_password(password, user.password):
            raise BadRequestError(_WRONG)
    elif (email or "").strip().lower() != user.email.lower():
        raise BadRequestError(_WRONG)


async def settle_company(session: AsyncSession, user: User) -> list[str]:
    """If the user owns a company, it must not be left without anyone to run it.
    The member who has been there longest takes over as owner; with nobody to
    take over the company goes, and its jobs with it. Returns logo files to remove."""
    found = await companies_repository.get_membership(session, user.id)
    if found is None:
        return []
    company, _mine = found
    # Another owner (always so when the leaver is not the owner): nothing to settle,
    # the cascade removes the leaver's membership.
    leaders = await companies_repository.other_leaders(session, company.id, user.id)
    if any(member.role == MemberRole.OWNER for member in leaders):
        return []
    if leaders:
        leaders[0].role = MemberRole.OWNER.value
        await session.flush()
        return []
    await companies_repository.delete_company(session, company)
    return [company.logo_key] if company.logo_key else []


async def delete_account(
    session: AsyncSession,
    storage: FileStorage,
    user: User,
    password: str | None,
    email: str | None,
) -> None:
    """Delete the account and everything the database holds about it. The row goes
    in ONE commit (the database cascades to sessions, profile, CVs, connections,
    endorsements both ways, ...). Files are removed after, so a failure there leaves
    a stray file, never an account that is half deleted."""
    confirm_identity(user, password, email)
    user_id = user.id
    keys = await repository.file_keys(session, user_id)
    keys += await settle_company(session, user)
    await repository.delete_user(session, user_id)
    await session.commit()

    for key in keys:
        try:
            await storage.delete(key)
        except Exception:
            # The account is gone; do not fail the request over a file. The key
            # is in the log so it can be removed by hand.
            logger.exception("Could not delete stored file %s of deleted user %s", key, user_id)


def _when(value: datetime | None) -> str | None:
    return value.astimezone(UTC).isoformat() if value else None


async def export_account(session: AsyncSession, user: User, profile: Any) -> dict[str, Any]:
    """Everything Patron holds about this user, as plain data. Their own words and
    records only: not password hashes, tokens, verification codes, uploaded files,
    or the contact details of other people."""
    user_id: uuid.UUID = user.id

    def endorsement(row: Any) -> dict[str, Any]:
        item, job, company, candidate_name, endorser_name = row
        return {
            "reference_code": item.reference_code,
            "type": item.type,
            "your_part": "candidate" if item.candidate_id == user_id else "endorser",
            "candidate": candidate_name,
            "endorser": endorser_name,
            "job": job.title,
            "company": company.name,
            "status": item.status,
            "company_status": item.company_status,
            "request_note": item.request_note,
            "recommendation": item.recommendation,
            "decline_reason": item.decline_reason,
            "created_at": _when(item.created_at),
            "responded_at": _when(item.responded_at),
            "expires_at": _when(item.expires_at),
        }

    endorsements = await repository.export_endorsements(session, user_id)
    return jsonable_encoder(
        {
            "exported_at": datetime.now(UTC).isoformat(),
            "account": {
                "id": user.id,
                "email": user.email,
                "full_name": user.full_name,
                "roles": user.roles,
                "email_verified": user.is_email_verified,
                "sign_in_methods": sorted(
                    [
                        *(["password"] if user.password else []),
                        *(i.provider for i in user.identities),
                    ]
                ),
                "created_at": _when(user.created_at),
            },
            "profile": ProfileRead.model_validate(profile).model_dump(mode="json"),
            "cvs": [
                {
                    "name": cv.name,
                    "template": cv.template,
                    "is_default": cv.is_default,
                    "created_at": _when(cv.created_at),
                    "updated_at": _when(cv.updated_at),
                    "data": cv.data,
                }
                for cv in await repository.export_cvs(session, user_id)
            ],
            "connections": [
                {"name": name, "since": _when(since)}
                for name, since in await repository.export_connections(session, user_id)
            ],
            "connection_requests": [
                {
                    "from": sender_name,
                    "to": receiver_name,
                    "status": request.status,
                    "sent_at": _when(request.created_at),
                    "answered_at": _when(request.responded_at),
                }
                for request, sender_name, receiver_name in (
                    await repository.export_connection_requests(session, user_id)
                )
            ],
            "endorsements_written": [
                endorsement(r) for r in endorsements if r[0].endorser_id == user_id
            ],
            "endorsements_received": [
                endorsement(r) for r in endorsements if r[0].candidate_id == user_id
            ],
            "verified_emails": [
                {"email": v.email, "kind": v.kind, "verified_at": _when(v.verified_at)}
                for v in await repository.export_email_verifications(session, user_id)
            ],
            "verification_documents": [
                {
                    "kind": d.kind,
                    "filename": d.filename,
                    "status": d.status,
                    "uploaded_at": _when(d.created_at),
                    "reviewed_at": _when(d.reviewed_at),
                }
                for d in await repository.export_documents(session, user_id)
            ],
            "saved_jobs": [
                {"job": job.title, "company": company.name, "saved_at": _when(saved.created_at)}
                for saved, job, company in await repository.export_saved_jobs(session, user_id)
            ],
            "notifications": [
                {
                    "type": n.type,
                    "title": n.title,
                    "body": n.body,
                    "read_at": _when(n.read_at),
                    "created_at": _when(n.created_at),
                }
                for n in await repository.export_notifications(session, user_id)
            ],
        }
    )
