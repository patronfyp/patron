"""Queries for the skills table. No rules here. STANDARDS.md §2.3."""

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Skill


async def add_uses(session: AsyncSession, skills: dict[str, str]) -> None:
    """Count one more use of each skill (`key -> name`), adding new ones. One
    statement for all of them, safe when two people add the same skill at once."""
    if not skills:
        return
    statement = insert(Skill).values(
        [{"key": key, "name": name, "uses": 1} for key, name in skills.items()]
    )
    await session.execute(
        statement.on_conflict_do_update(index_elements=[Skill.key], set_={"uses": Skill.uses + 1})
    )


# The largest character there is: every key that starts with a prefix sorts
# before "prefix" + this.
_LAST_CHARACTER = "􏿿"


async def search(session: AsyncSession, prefix: str, *, min_uses: int, limit: int) -> list[str]:
    """Names of skills whose key starts with `prefix`, most used first. Only
    curated ones, or ones used at least `min_uses` times.

    Written as a range on the key rather than LIKE: a range uses the unique
    index even when Postgres plans the statement without knowing the prefix
    (it does after a few runs), where LIKE would read the whole table.
    """
    result = await session.scalars(
        select(Skill.name)
        .where(
            Skill.key >= prefix,
            Skill.key < prefix + _LAST_CHARACTER,
            or_(Skill.curated, Skill.uses >= min_uses),
        )
        .order_by(Skill.uses.desc(), Skill.key)
        .limit(limit)
    )
    return list(result)
