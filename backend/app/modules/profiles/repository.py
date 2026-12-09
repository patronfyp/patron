"""Database queries for profiles - no business decisions here."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
