"""Rules for the skills autocomplete (#174, ADR 0031). STANDARDS.md §2.3."""

from sqlalchemy.ext.asyncio import AsyncSession

from . import repository
from .schemas import SkillSuggestions

# A skill nobody vetted is suggested once two additions have seen it: one odd
# word typed by one person stays out of everyone else's list.
MIN_USES = 2
MAX_SUGGESTIONS = 10
MAX_SKILL_LENGTH = 50


def _key(skill: str) -> str:
    return " ".join(skill.split()).lower()


async def record(session: AsyncSession, before: list[str] | None, after: list[str]) -> None:
    """Count the skills in `after` that were not in `before` - a profile or a
    job whose skills just changed. A skill kept across edits is not counted
    again, so saving twice doesn't make it popular. Part of the caller's
    transaction: nothing here commits."""
    known = {_key(skill) for skill in before or []}
    added: dict[str, str] = {}
    for skill in after:
        name = " ".join(skill.split())
        key = _key(skill)
        if key and key not in known and len(name) <= MAX_SKILL_LENGTH:
            added.setdefault(key, name)
    await repository.add_uses(session, added)


async def suggest(session: AsyncSession, q: str) -> SkillSuggestions:
    """Skills starting with what has been typed. Nothing typed, nothing suggested."""
    prefix = _key(q)
    if not prefix:
        return SkillSuggestions(items=[])
    names = await repository.search(
        session, prefix[:MAX_SKILL_LENGTH], min_uses=MIN_USES, limit=MAX_SUGGESTIONS
    )
    return SkillSuggestions(items=names)
