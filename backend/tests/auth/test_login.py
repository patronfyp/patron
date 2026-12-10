"""Tests for POST /api/v1/auth/login. Refreshing and signing out are in test_sessions.py."""

from httpx import AsyncClient

from app.core.database import SessionLocal
from app.modules.auth.models import User

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"

_EMAIL = "login@test.com"
_PASSWORD = "secret123"


async def _register(client: AsyncClient) -> str:
    """Register the test user and return their id."""
    response = await client.post(
        REGISTER_URL,
        json={
            "email": _EMAIL,
            "password": _PASSWORD,
            "full_name": "Login Test",
            "role": "candidate",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


class TestLogin:
    async def test_valid_login_returns_an_access_token_and_sets_the_refresh_cookie(
        self, client: AsyncClient, clean_users_table: None
    ) -> None:
        """The refresh token is never in the body (ADR 0034); see test_sessions.py."""
        await _register(client)

        response = await client.post(LOGIN_URL, json={"email": _EMAIL, "password": _PASSWORD})

        assert response.status_code == 200
        body = response.json()
        assert body["access_token"]
        assert "refresh_token" not in body
        assert body["token_type"] == "bearer"
        assert client.cookies.get("patron_refresh")

    async def test_login_is_case_insensitive_on_email(
        self, client: AsyncClient, clean_users_table: None
    ) -> None:
        await _register(client)

        response = await client.post(
            LOGIN_URL, json={"email": "LOGIN@TEST.COM", "password": _PASSWORD}
        )

        assert response.status_code == 200

    async def test_wrong_password_is_rejected(
        self, client: AsyncClient, clean_users_table: None
    ) -> None:
        await _register(client)

        response = await client.post(LOGIN_URL, json={"email": _EMAIL, "password": "wrong-one"})

        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid email or password"

    async def test_unknown_email_is_rejected(
        self, client: AsyncClient, clean_users_table: None
    ) -> None:
        response = await client.post(LOGIN_URL, json={"email": "nobody@test.com", "password": "x"})

        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid email or password"

    async def test_wrong_password_and_unknown_email_give_the_identical_message(
        self, client: AsyncClient, clean_users_table: None
    ) -> None:
        """STANDARDS.md §6, rule 10 - confirming which one was wrong tells an
        attacker whether an account exists for that email."""
        await _register(client)

        wrong_password = await client.post(LOGIN_URL, json={"email": _EMAIL, "password": "wrong"})
        unknown_email = await client.post(
            LOGIN_URL, json={"email": "nobody@test.com", "password": "x"}
        )

        assert wrong_password.json()["detail"] == unknown_email.json()["detail"]
        assert wrong_password.status_code == unknown_email.status_code == 401

    async def test_a_user_with_no_password_gets_a_clean_401(
        self, client: AsyncClient, clean_users_table: None
    ) -> None:
        """A future LinkedIn-only account (Module 1.1) has password=None.
        Attempting password login against it must not crash."""
        async with SessionLocal() as session:
            session.add(User(email="oauth-only@test.com", full_name="OAuth Only"))
            await session.commit()

        response = await client.post(
            LOGIN_URL, json={"email": "oauth-only@test.com", "password": "anything"}
        )

        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid email or password"
