"""Database access for CVs. No rules here, only queries. STANDARDS.md §2.3."""

import uuid
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import User

from .models import Cv

# What a list needs: everything but the content.
_SUMMARY_COLUMNS = (Cv.id, Cv.name, Cv.template, Cv.is_default, Cv.version, Cv.updated_at)


async def lock_owner(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Hold the user's row until the transaction ends, so two creates at once
    can't both pass the "5 CVs" check."""
    await session.execute(select(User.id).where(User.id == user_id).with_for_update())


async def count_for_user(session: AsyncSession, user_id: uuid.UUID) -> int:
    result = await session.execute(
        select(func.count()).select_from(Cv).where(Cv.user_id == user_id)
    )
    return result.scalar_one()


async def list_for_user(session: AsyncSession, user_id: uuid.UUID) -> list[Any]:
    """Names and dates, most recently edited first. At most 5 rows."""
    result = await session.execute(
        select(*_SUMMARY_COLUMNS).where(Cv.user_id == user_id).order_by(Cv.updated_at.desc())
    )
    return list(result.all())


async def latest_data(session: AsyncSession, user_id: uuid.UUID) -> dict[str, Any] | None:
    """The content of the CV edited most recently, or None without a CV."""
    result = await session.execute(
        select(Cv.data).where(Cv.user_id == user_id).order_by(Cv.updated_at.desc()).limit(1)
    )
    return result.scalar_one_or_none()


async def default_data(session: AsyncSession, user_id: uuid.UUID) -> dict[str, Any] | None:
    """The content of the person's default CV, or None without one."""
    result = await session.execute(
        select(Cv.data).where(Cv.user_id == user_id, Cv.is_default).limit(1)
    )
    return result.scalar_one_or_none()


async def get_for_user(session: AsyncSession, user_id: uuid.UUID, cv_id: uuid.UUID) -> Cv | None:
    result = await session.execute(select(Cv).where(Cv.id == cv_id, Cv.user_id == user_id))
    return result.scalar_one_or_none()


async def create(session: AsyncSession, cv: Cv) -> Cv:
    session.add(cv)
    await session.flush()
    await session.refresh(cv)
    return cv


async def save_content(
    session: AsyncSession,
    user_id: uuid.UUID,
    cv_id: uuid.UUID,
    *,
    version: int,
    data: dict[str, Any],
) -> bool:
    """Replace the content only if the CV is still at `version`. One statement,
    so of two saves from the same version exactly one wins. False means no row
    matched (stale version, or not this user's CV)."""
    result = await session.execute(
        update(Cv)
        .where(Cv.id == cv_id, Cv.user_id == user_id, Cv.version == version)
        .values(data=data, version=Cv.version + 1)
    )
    return result.rowcount == 1


async def clear_default(session: AsyncSession, user_id: uuid.UUID) -> None:
    await session.execute(
        update(Cv).where(Cv.user_id == user_id, Cv.is_default.is_(True)).values(is_default=False)
    )


async def latest_other(session: AsyncSession, user_id: uuid.UUID, cv_id: uuid.UUID) -> Cv | None:
    """The user's most recently edited CV other than `cv_id`."""
    result = await session.execute(
        select(Cv)
        .where(Cv.user_id == user_id, Cv.id != cv_id)
        .order_by(Cv.updated_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def delete(session: AsyncSession, cv: Cv) -> None:
    await session.delete(cv)
    await session.flush()
