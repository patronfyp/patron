"""Sessions: the refresh token in an httpOnly cookie, used once and replaced,
and ended by sign-out (ADR 0034)."""

import hashlib
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select, update
from starlette.responses import Response as StarletteResponse

from app.core.config import Settings
from app.core.database import SessionLocal
from app.modules.auth import router as auth_router
from app.modules.auth.models import RefreshToken, User
from app.modules.auth.service import IssuedSession
from tests.auth.helpers import (
    COOKIE,
    FROM_THE_APP,
    LOGIN_URL,
    LOGOUT_ALL_URL,
    LOGOUT_URL,
    ME_URL,
    PASSWORD,
    REFRESH_URL,
    age_rotation,
    another_browser,
    holding,
    log_in,
    sign_up,
    signed_in,
)
from tests.core.test_production_settings import SAFE

pytestmark = pytest.mark.usefixtures("clean_users_table")


def set_cookie_of(response: Response) -> str:
    return response.headers["set-cookie"]


# --- the cookie ----------------------------------------------------------------


async def test_login_puts_the_refresh_token_in_an_httponly_cookie_not_the_body(
    client: AsyncClient,
) -> None:
    await sign_up(client)

    response = await log_in(client)

    assert set(response.json()) == {"access_token", "token_type"}
    cookie = set_cookie_of(response)
    assert cookie.startswith(f"{COOKIE}=")
    assert "HttpOnly" in cookie
    assert "Path=/api/v1/auth" in cookie
    assert "SameSite=lax" in cookie
    assert f"Max-Age={7 * 86400}" in cookie
    # Secure only in production: plain-HTTP clients (CI) drop Secure cookies.
    assert "Secure" not in cookie


async def test_without_keep_me_signed_in_it_is_a_session_cookie(client: AsyncClient) -> None:
    await sign_up(client)

    response = await log_in(client, keep_signed_in=False)

    assert "Max-Age" not in set_cookie_of(response)
    assert "expires" not in set_cookie_of(response).lower()


def test_in_production_the_cookie_is_secure() -> None:
    response = StarletteResponse()
    issued = IssuedSession("access", "refresh", persistent=True)
    production = Settings(_env_file=None, **SAFE)

    original = auth_router.get_settings
    auth_router.get_settings = lambda: production
    try:
        auth_router._set_refresh_cookie(response, issued)
    finally:
        auth_router.get_settings = original

    assert "Secure" in response.headers["set-cookie"]
    assert "HttpOnly" in response.headers["set-cookie"]


async def test_only_a_hash_of_the_token_is_stored(client: AsyncClient) -> None:
    token = await signed_in(client)

    async with SessionLocal() as session:
        rows = (await session.scalars(select(RefreshToken))).all()

    assert [row.token_hash for row in rows] == [hashlib.sha256(token.encode()).hexdigest()]
    assert token not in rows[0].token_hash


# --- refreshing ----------------------------------------------------------------


async def test_refreshing_gives_a_new_access_token_and_a_new_cookie(client: AsyncClient) -> None:
    old = await signed_in(client)

    response = await client.post(REFRESH_URL, headers=FROM_THE_APP)

    assert response.status_code == 200
    assert set(response.json()) == {"access_token", "token_type"}
    new = client.cookies.get(COOKIE)
    assert new and new != old
    me = await client.get(
        ME_URL, headers={"Authorization": f"Bearer {response.json()['access_token']}"}
    )
    assert me.status_code == 200


async def test_the_session_cookie_stays_a_session_cookie_when_refreshed(
    client: AsyncClient,
) -> None:
    await signed_in(client, keep_signed_in=False)

    response = await client.post(REFRESH_URL, headers=FROM_THE_APP)

    assert "Max-Age" not in set_cookie_of(response)


async def test_an_old_token_shown_again_ends_the_whole_sign_in(client: AsyncClient) -> None:
    """A copy has been taken: the real browser holds the newer token."""
    old = await signed_in(client)
    await client.post(REFRESH_URL, headers=FROM_THE_APP)
    newest = client.cookies.get(COOKIE)
    await age_rotation(old)

    stolen_copy = await client.post(REFRESH_URL, headers=holding(old))
    real_browser = await client.post(REFRESH_URL, headers=holding(newest))

    assert stolen_copy.status_code == 401
    assert real_browser.status_code == 401


async def test_another_sign_in_survives_a_reuse(client: AsyncClient) -> None:
    old = await signed_in(client)
    async with another_browser() as phone:
        await log_in(phone)
        await client.post(REFRESH_URL, headers=FROM_THE_APP)
        await age_rotation(old)

        await client.post(REFRESH_URL, headers=holding(old))

        assert (await phone.post(REFRESH_URL, headers=FROM_THE_APP)).status_code == 200


async def test_two_tabs_refreshing_at_once_are_not_taken_for_theft(client: AsyncClient) -> None:
    """The second request carries the token the first just replaced."""
    old = await signed_in(client)
    first = await client.post(REFRESH_URL, headers=FROM_THE_APP)
    first_next = client.cookies.get(COOKIE)

    second = await client.post(REFRESH_URL, headers=holding(old))

    assert first.status_code == second.status_code == 200
    # The first tab's token still works: nothing was ended.
    assert (await client.post(REFRESH_URL, headers=holding(first_next))).status_code == 200


@pytest.mark.parametrize("cookie", [None, "", "not-a-token", "A" * 43])
async def test_no_cookie_or_a_wrong_one_is_refused(client: AsyncClient, cookie: str | None) -> None:
    headers = holding(cookie) if cookie is not None else dict(FROM_THE_APP)

    response = await client.post(REFRESH_URL, headers=headers)

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired refresh token"


async def test_an_expired_token_is_refused(client: AsyncClient) -> None:
    token = await signed_in(client)
    async with SessionLocal() as session:
        await session.execute(
            update(RefreshToken).values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        await session.commit()

    assert (await client.post(REFRESH_URL, headers=holding(token))).status_code == 401


async def test_a_deactivated_account_cannot_refresh(client: AsyncClient) -> None:
    token = await signed_in(client)
    async with SessionLocal() as session:
        await session.execute(update(User).values(is_active=False))
        await session.commit()

    assert (await client.post(REFRESH_URL, headers=holding(token))).status_code == 401


async def test_an_access_token_is_not_a_refresh_token(client: AsyncClient) -> None:
    await sign_up(client)
    access = (await log_in(client)).json()["access_token"]

    response = await client.post(REFRESH_URL, headers=holding(access))

    assert response.status_code == 401


async def test_expired_tokens_of_a_user_are_cleared_when_they_sign_in(client: AsyncClient) -> None:
    await signed_in(client)
    async with SessionLocal() as session:
        await session.execute(
            update(RefreshToken).values(expires_at=datetime.now(UTC) - timedelta(days=1))
        )
        await session.commit()

    await log_in(client)

    async with SessionLocal() as session:
        left = (await session.scalars(select(RefreshToken))).all()
    assert len(left) == 1
    assert left[0].expires_at > datetime.now(UTC)


# --- only the app may use the cookie -------------------------------------------


async def test_a_request_without_the_app_header_is_refused(client: AsyncClient) -> None:
    token = await signed_in(client)

    refresh = await client.post(REFRESH_URL, headers={"Cookie": f"{COOKIE}={token}"})
    logout = await client.post(LOGOUT_URL, headers={"Cookie": f"{COOKIE}={token}"})

    assert refresh.status_code == 403
    assert logout.status_code == 403


async def test_a_request_from_another_site_is_refused(client: AsyncClient) -> None:
    token = await signed_in(client)

    refused = await client.post(
        REFRESH_URL, headers={**holding(token), "Origin": "https://evil.example.com"}
    )
    allowed = await client.post(
        REFRESH_URL, headers={**holding(token), "Origin": "http://localhost:5173"}
    )

    assert refused.status_code == 403
    assert allowed.status_code == 200


# --- signing out ----------------------------------------------------------------


async def test_logging_out_ends_the_sign_in_and_removes_the_cookie(client: AsyncClient) -> None:
    token = await signed_in(client)

    response = await client.post(LOGOUT_URL, headers=FROM_THE_APP)

    assert response.status_code == 204
    assert "Max-Age=0" in set_cookie_of(response)
    assert (await client.post(REFRESH_URL, headers=holding(token))).status_code == 401


async def test_logging_out_is_fine_with_no_cookie(client: AsyncClient) -> None:
    assert (await client.post(LOGOUT_URL, headers=FROM_THE_APP)).status_code == 204
    assert (await client.post(LOGOUT_URL, headers=holding("not-a-token"))).status_code == 204


async def test_logging_out_leaves_other_devices_signed_in(client: AsyncClient) -> None:
    await signed_in(client)
    async with another_browser() as phone:
        await log_in(phone)

        await client.post(LOGOUT_URL, headers=FROM_THE_APP)

        assert (await phone.post(REFRESH_URL, headers=FROM_THE_APP)).status_code == 200


async def test_logging_out_everywhere_ends_every_device(client: AsyncClient) -> None:
    await signed_in(client)
    async with another_browser() as phone:
        await log_in(phone)
        access = (await log_in(client)).json()["access_token"]

        response = await client.post(LOGOUT_ALL_URL, headers={"Authorization": f"Bearer {access}"})

        assert response.status_code == 204
        assert (await client.post(REFRESH_URL, headers=FROM_THE_APP)).status_code == 401
        assert (await phone.post(REFRESH_URL, headers=FROM_THE_APP)).status_code == 401


async def test_logging_out_everywhere_needs_an_access_token(client: AsyncClient) -> None:
    assert (await client.post(LOGOUT_ALL_URL)).status_code == 401


async def test_logging_out_everywhere_leaves_other_accounts_alone(client: AsyncClient) -> None:
    await signed_in(client)
    access = (await log_in(client)).json()["access_token"]
    async with another_browser() as stranger:
        await sign_up(stranger, "sara@example.com")
        await log_in(stranger, "sara@example.com")

        await client.post(LOGOUT_ALL_URL, headers={"Authorization": f"Bearer {access}"})

        assert (await stranger.post(REFRESH_URL, headers=FROM_THE_APP)).status_code == 200


# --- changing the password ends every sign-in -----------------------------------


async def test_a_new_password_ends_other_devices_and_starts_a_new_session_here(
    client: AsyncClient,
) -> None:
    await signed_in(client)
    async with another_browser() as phone:
        await log_in(phone)
        old_here = client.cookies.get(COOKIE)
        access = (await log_in(client)).json()["access_token"]

        changed = await client.post(
            "/api/v1/auth/password/change",
            headers={"Authorization": f"Bearer {access}"},
            json={"current_password": PASSWORD, "new_password": "brand-new-456"},
        )

        assert changed.status_code == 200
        assert set(changed.json()) == {"access_token", "token_type"}
        assert (await phone.post(REFRESH_URL, headers=FROM_THE_APP)).status_code == 401
        assert (await client.post(REFRESH_URL, headers=holding(old_here))).status_code == 401
        # This browser got a fresh cookie, which works.
        assert (await client.post(REFRESH_URL, headers=FROM_THE_APP)).status_code == 200


@pytest.mark.parametrize(("keep", "has_max_age"), [(True, True), (False, False)])
async def test_a_password_change_keeps_the_choice_to_stay_signed_in(
    client: AsyncClient, keep: bool, has_max_age: bool
) -> None:
    """A shared computer's session cookie must not become a 7-day one."""
    await sign_up(client)
    access = (await log_in(client, keep_signed_in=keep)).json()["access_token"]

    changed = await client.post(
        "/api/v1/auth/password/change",
        headers={"Authorization": f"Bearer {access}"},
        json={"current_password": PASSWORD, "new_password": "brand-new-456"},
    )

    assert ("Max-Age" in set_cookie_of(changed)) is has_max_age


async def test_a_login_right_after_a_password_change_is_not_caught_by_it(
    client: AsyncClient,
) -> None:
    await signed_in(client)
    access = (await log_in(client)).json()["access_token"]
    await client.post(
        "/api/v1/auth/password/change",
        headers={"Authorization": f"Bearer {access}"},
        json={"current_password": PASSWORD, "new_password": "brand-new-456"},
    )

    login = await client.post(
        LOGIN_URL, json={"email": "ali@example.com", "password": "brand-new-456"}
    )

    assert login.status_code == 200
    assert (await client.post(REFRESH_URL, headers=FROM_THE_APP)).status_code == 200


def test_a_cookie_that_needs_https_is_not_allowed_where_there_is_none() -> None:
    with pytest.raises(ValueError, match="REFRESH_COOKIE_SAMESITE"):
        Settings(
            _env_file=None,
            secret_key="x" * 40,
            database_url="postgresql+asyncpg://u:p@localhost/db",
            app_env="development",
            refresh_cookie_samesite="none",
        )


def test_samesite_none_is_allowed_in_production() -> None:
    assert Settings(_env_file=None, **{**SAFE, "refresh_cookie_samesite": "none"})
