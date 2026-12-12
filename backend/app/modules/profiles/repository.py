"""Database queries for profiles - no business decisions here."""

import uuid
from datetime import datetime

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.auth.models import User
from app.modules.companies.models import Company
from app.modules.connections.models import Connection, ConnectionRequest
from app.modules.cvs.models import Cv
from app.modules.endorsements.models import Endorsement
from app.modules.jobs.models import Job, SavedJob
from app.modules.notifications.models import Notification
from app.modules.verification.models import EmailVerification, VerificationDocument

from .models import Profile


async def get_by_user_id(session: AsyncSession, user_id: uuid.UUID) -> Profile | None:
    stmt = select(Profile).where(Profile.user_id == user_id)
    return await session.scalar(stmt)


async def skills_of(session: AsyncSession, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    """The skills on each user's profile. A user with no profile is left out."""
    rows = await session.execute(
        select(Profile.user_id, Profile.skills).where(Profile.user_id.in_(user_ids))
    )
    return dict(rows.all())


async def create_for_user(session: AsyncSession, user_id: uuid.UUID) -> Profile:
    """Insert an empty profile at step 1. Assumes none exists yet - checking
    that is the service's decision."""
    profile = Profile(user_id=user_id)
    session.add(profile)
    await session.commit()
    await session.refresh(profile)
    return profile


async def save(session: AsyncSession, profile: Profile) -> Profile:
    """Persist changes already applied to a loaded profile."""
    await session.commit()
    await session.refresh(profile)
    return profile


# --- leaving Patron and the data export (#224, ADR 0035) -----------------------


async def file_keys(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    """Every stored file that belongs to this user: photo, uploaded CV, documents."""
    own = (
        await session.execute(
            select(Profile.photo_key, Profile.cv_key).where(Profile.user_id == user_id)
        )
    ).first()
    documents = await session.scalars(
        select(VerificationDocument.file_key).where(VerificationDocument.user_id == user_id)
    )
    keys = [*(own or ()), *documents]
    return [key for key in keys if key]


async def delete_user(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Delete the row; the database cascades to everything that points at it.
    The caller commits."""
    await session.execute(delete(User).where(User.id == user_id))


async def export_cvs(session: AsyncSession, user_id: uuid.UUID) -> list[Cv]:
    stmt = select(Cv).where(Cv.user_id == user_id).order_by(Cv.created_at)
    return list((await session.scalars(stmt)).all())


async def export_connections(
    session: AsyncSession, user_id: uuid.UUID
) -> list[tuple[str, datetime]]:
    """(the other person's name, since when)."""
    other = aliased(User)
    stmt = (
        select(other.full_name, Connection.created_at)
        .join(
            other,
            or_(
                (Connection.user_a_id == user_id) & (other.id == Connection.user_b_id),
                (Connection.user_b_id == user_id) & (other.id == Connection.user_a_id),
            ),
        )
        .order_by(Connection.created_at)
    )
    return [(name, since) for name, since in (await session.execute(stmt)).all()]


async def export_connection_requests(
    session: AsyncSession, user_id: uuid.UUID
) -> list[tuple[ConnectionRequest, str, str]]:
    """(request, sender's name, receiver's name) for requests sent or received."""
    sender, receiver = aliased(User), aliased(User)
    stmt = (
        select(ConnectionRequest, sender.full_name, receiver.full_name)
        .join(sender, sender.id == ConnectionRequest.sender_id)
        .join(receiver, receiver.id == ConnectionRequest.receiver_id)
        .where(
            or_(ConnectionRequest.sender_id == user_id, ConnectionRequest.receiver_id == user_id)
        )
        .order_by(ConnectionRequest.created_at)
    )
    return [(r, a, b) for r, a, b in (await session.execute(stmt)).all()]


async def export_endorsements(
    session: AsyncSession, user_id: uuid.UUID
) -> list[tuple[Endorsement, Job, Company, str, str]]:
    """Everything written by or about this user, with the other person's name:
    (endorsement, job, company, candidate name, endorser name)."""
    candidate, endorser = aliased(User), aliased(User)
    stmt = (
        select(Endorsement, Job, Company, candidate.full_name, endorser.full_name)
        .join(Job, Job.id == Endorsement.job_id)
        .join(Company, Company.id == Job.company_id)
        .join(candidate, candidate.id == Endorsement.candidate_id)
        .join(endorser, endorser.id == Endorsement.endorser_id)
        .where(or_(Endorsement.candidate_id == user_id, Endorsement.endorser_id == user_id))
        .order_by(Endorsement.created_at)
    )
    return [(e, j, c, cn, en) for e, j, c, cn, en in (await session.execute(stmt)).all()]


async def export_email_verifications(
    session: AsyncSession, user_id: uuid.UUID
) -> list[EmailVerification]:
    stmt = (
        select(EmailVerification)
        .where(EmailVerification.user_id == user_id)
        .order_by(EmailVerification.created_at)
    )
    return list((await session.scalars(stmt)).all())


async def export_documents(session: AsyncSession, user_id: uuid.UUID) -> list[VerificationDocument]:
    stmt = (
        select(VerificationDocument)
        .where(VerificationDocument.user_id == user_id)
        .order_by(VerificationDocument.created_at)
    )
    return list((await session.scalars(stmt)).all())


async def export_saved_jobs(
    session: AsyncSession, user_id: uuid.UUID
) -> list[tuple[SavedJob, Job, Company]]:
    stmt = (
        select(SavedJob, Job, Company)
        .join(Job, Job.id == SavedJob.job_id)
        .join(Company, Company.id == Job.company_id)
        .where(SavedJob.user_id == user_id)
        .order_by(SavedJob.created_at)
    )
    return [(s, j, c) for s, j, c in (await session.execute(stmt)).all()]


async def export_notifications(session: AsyncSession, user_id: uuid.UUID) -> list[Notification]:
    stmt = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at)
    )
    return list((await session.scalars(stmt)).all())
