"""Shared FastAPI dependencies. Protected endpoints take `current_user: CurrentUser`."""

from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.exceptions import UnauthorizedError
from app.core.llm import LLMClient, get_llm_client
from app.core.rate_limit import WRITES_PER_USER, RateLimiter, get_rate_limiter
from app.core.security import TokenType, decode_token, issued_before, token_user_id
from app.modules.auth import repository
from app.modules.auth.models import User

_INVALID_CREDENTIALS = "Could not validate credentials"

# auto_error=False: HTTPBearer would answer a missing header with 403; we want
# the same 401 as every other auth failure.
_bearer_scheme = HTTPBearer(auto_error=False)

SessionDep = Annotated[AsyncSession, Depends(get_session)]
# Rate limits (ADR 0021): `limiter: LimiterDep`, then `await limiter.hit(...)`.
LimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]

_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
CredentialsDep = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)]


async def get_current_user(
    request: Request,
    credentials: CredentialsDep,
    session: SessionDep,
    limiter: LimiterDep,
) -> User:
    """The signed-in user, or 401 for a missing, bad or expired token, or an
    inactive user. Every change they make is also counted here (ADR 0033), so a
    new endpoint is limited without anyone remembering to."""
    if credentials is None:
        raise UnauthorizedError(_INVALID_CREDENTIALS)

    try:
        payload = decode_token(credentials.credentials, expected_type=TokenType.ACCESS)
        user_id = token_user_id(payload)
    except jwt.PyJWTError as exc:
        raise UnauthorizedError(_INVALID_CREDENTIALS) from exc

    user = await repository.get_by_id(session, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError(_INVALID_CREDENTIALS)
    # A password reset signs out every session that existed before it.
    if issued_before(payload, user.password_changed_at):
        raise UnauthorizedError(_INVALID_CREDENTIALS)

    if request.method in _WRITE_METHODS:
        await limiter.hit(WRITES_PER_USER, str(user.id))
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

# The AI model (ADR 0027): pass it to `ai.service.ask()`. Tests swap in a fake.
LLMDep = Annotated[LLMClient, Depends(get_llm_client)]
