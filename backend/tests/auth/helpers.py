"""Sign-in steps for the session tests (ADR 0034). The refresh token lives in a
cookie, so a test that needs "another browser" needs another client."""

import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import update

from app.core.database import SessionLocal
from app.main import app
from app.modules.auth.models import RefreshToken

API = "/api/v1/auth"
REGISTER_URL = f"{API}/register"
LOGIN_URL = f"{API}/login"
REFRESH_URL = f"{API}/refresh"
LOGOUT_URL = f"{API}/logout"
LOGOUT_ALL_URL = f"{API}/logout-all"
ME_URL = f"{API}/me"

COOKIE = "patron_refresh"
PASSWORD = "secret123"
# What the app sends on every call that uses the cookie.
FROM_THE_APP = {"X-Requested-With": "patron"}


async def sign_up(client: AsyncClient, email: str = "ali@example.com") -> None:
    response = await client.post(
        REGISTER_URL,
        json={"email": email, "password": PASSWORD, "full_name": "Ali", "role": "candidate"},
    )
    assert response.status_code == 201


async def log_in(client: AsyncClient, email: str = "ali@example.com", **extra) -> Response:
    response = await client.post(LOGIN_URL, json={"email": email, "password": PASSWORD, **extra})
    assert response.status_code == 200
    return response


async def signed_in(client: AsyncClient, email: str = "ali@example.com", **extra) -> str:
    """Sign up and in; the client now holds the cookie. Returns the refresh token."""
    await sign_up(client, email)
    await log_in(client, email, **extra)
    token = client.cookies.get(COOKIE)
    assert token
    return token


def holding(token: str) -> dict:
    """Headers that send exactly this refresh token, as the app would."""
    return {"Cookie": f"{COOKIE}={token}", **FROM_THE_APP}


@asynccontextmanager
async def another_browser() -> AsyncIterator[AsyncClient]:
    """A client with its own cookies: a second device."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as other:
        yield other


async def age_rotation(token: str, seconds: int = 60) -> None:
    """Make a token's replacement older, so it is no longer "two tabs at once"."""
    digest = hashlib.sha256(token.encode()).hexdigest()
    async with SessionLocal() as session:
        await session.execute(
            update(RefreshToken)
            .where(RefreshToken.token_hash == digest)
            .values(rotated_at=datetime.now(UTC) - timedelta(seconds=seconds))
        )
        await session.commit()
