"""HTTP layer for the AI module. AI features themselves live in their own
modules (jobs, endorsements, profiles) and call `ai.service.ask()`; this only
tells the frontend whether to offer them. STANDARDS.md §2.3."""

from fastapi import APIRouter

from app.api.deps import CurrentUser, LLMDep

from . import service
from .schemas import AiStatus

router = APIRouter(prefix="/ai", tags=["ai"])

_UNAUTHORIZED = {401: {"description": "Missing, invalid or expired access token"}}


@router.get(
    "/status",
    response_model=AiStatus,
    summary="Whether AI features are available",
    responses=_UNAUTHORIZED,
)
async def get_ai_status(_current_user: CurrentUser, llm: LLMDep) -> AiStatus:
    """`available` is false when no AI provider is configured. Even when true,
    one call can still fail (503 `ai_unavailable`) if the provider is down."""
    return AiStatus(available=service.is_available(llm))
