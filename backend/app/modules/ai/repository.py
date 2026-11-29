"""Reads and writes for cached AI answers. No rules here - the service decides."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from .models import AiResult


async def get_cached(session: AsyncSession, kind: str, input_hash: str) -> AiResult | None:
    """The stored answer to this exact question, if there is one."""
    result = await session.execute(
        select(AiResult).where(AiResult.kind == kind, AiResult.input_hash == input_hash)
    )
    return result.scalar_one_or_none()


async def save_cached(
    session: AsyncSession, kind: str, input_hash: str, output: dict[str, Any], model: str
) -> None:
    """Store an answer. If two requests asked at once, the first one stays."""
    await session.execute(
        insert(AiResult)
        .values(kind=kind, input_hash=input_hash, output=output, model=model)
        .on_conflict_do_nothing(constraint="uq_ai_results_kind_input_hash")
    )
    await session.commit()
