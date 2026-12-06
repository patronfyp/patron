"""HTTP layer for the skills autocomplete (#174). URL, validation, response
shape - no business logic and no queries. STANDARDS.md §2.3."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, LimiterDep, SessionDep
from app.core.rate_limit import SKILL_SEARCH_PER_USER

from . import service
from .schemas import SkillSuggestions

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get(
    "",
    response_model=SkillSuggestions,
    summary="Suggest skills as someone types",
    responses={
        401: {"description": "Missing, invalid or expired access token"},
        429: {"description": "Too many searches"},
    },
)
async def suggest_skills(
    current_user: CurrentUser,
    session: SessionDep,
    limiter: LimiterDep,
    q: Annotated[str, Query(max_length=100, description="What has been typed so far")] = "",
) -> SkillSuggestions:
    """Up to 10 skill names that start with `q`, most used first. Empty `q`
    gives none. Case and extra spaces don't matter."""
    await limiter.hit(SKILL_SEARCH_PER_USER, str(current_user.id))
    return await service.suggest(session, q)
