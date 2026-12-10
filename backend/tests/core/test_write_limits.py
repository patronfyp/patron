"""The limits on what used to have none, the default for every write, and that a
new endpoint cannot be left out (#220, ADR 0033). The limiter itself is tested
in test_rate_limit.py."""

import importlib
import inspect
from collections.abc import Callable
from pathlib import Path

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi import APIRouter
from fastapi.routing import APIRoute
from httpx import AsyncClient
from redis.asyncio import Redis

from app import modules
from app.api.deps import get_current_user
from app.core import rate_limit
from app.core.rate_limit import (
    COMPANY_CREATES_PER_USER,
    COMPANY_INVITES_PER_ADDRESS,
    COMPANY_INVITES_PER_USER,
    INVITE_TOKEN_PER_IP,
    JOB_CREATES_PER_USER,
    JOB_PUBLISHES_PER_USER,
    PASSWORD_CHANGE_PER_USER,
    PROFILE_UPDATES_PER_USER,
    REFRESH_PER_IP,
    UPLOADS_PER_USER,
    WRITES_PER_USER,
    Limit,
    RateLimiter,
    get_rate_limiter,
)
from app.main import app
from tests.companies.helpers import COMPANY_URL, GARNER, garner_owner, verified_recruiter
from tests.connections.helpers import PASSWORD, user
from tests.endorsements.helpers import JOBS_URL, POSTING
from tests.fakes import RecordingSender

pytestmark = pytest.mark.usefixtures("clean_users_table")

API = "/api/v1"
INVITES_URL = f"{COMPANY_URL}/invites"
PNG = ("a.png", b"not really a picture", "image/png")


@pytest.fixture
def enable_limits(redis: FakeRedis) -> Callable[[], RateLimiter]:
    """Limits on, from the moment the test calls this: the sign-ups and logins it
    sets up first are not counted."""

    def _enable() -> RateLimiter:
        real = RateLimiter(redis)
        app.dependency_overrides[get_rate_limiter] = lambda: real
        return real

    return _enable


async def my_id(client: AsyncClient, headers: dict) -> str:
    return (await client.get(f"{API}/auth/me", headers=headers)).json()["id"]


async def use_up(limiter: RateLimiter, limit: Limit, identity: str) -> None:
    for _ in range(limit.max_attempts):
        await limiter.hit(limit, identity)


# --- email, files and rows ----------------------------------------------------


async def test_a_sender_of_invites_has_a_daily_limit(
    client: AsyncClient, sender: RecordingSender, enable_limits: Callable[[], RateLimiter]
) -> None:
    owner = await garner_owner(client, sender)
    limiter = enable_limits()
    await use_up(limiter, COMPANY_INVITES_PER_USER, await my_id(client, owner))

    refused = await client.post(
        INVITES_URL, headers=owner, json={"email": "new@garner.com", "role": "interviewer"}
    )

    assert refused.status_code == 429
    assert sender.sent[-1]["to"] != "new@garner.com"


async def test_one_address_cannot_be_mail_bombed_by_invites(
    client: AsyncClient, sender: RecordingSender, enable_limits: Callable[[], RateLimiter]
) -> None:
    owner = await garner_owner(client, sender)
    limiter = enable_limits()
    await use_up(limiter, COMPANY_INVITES_PER_ADDRESS, "new@garner.com")

    refused = await client.post(
        INVITES_URL, headers=owner, json={"email": "new@garner.com", "role": "interviewer"}
    )
    other = await client.post(
        INVITES_URL, headers=owner, json={"email": "other@garner.com", "role": "interviewer"}
    )

    assert refused.status_code == 429
    assert other.status_code == 201


async def test_invite_links_cannot_be_hammered(
    client: AsyncClient, enable_limits: Callable[[], RateLimiter]
) -> None:
    enable_limits()
    statuses = [
        (
            await client.post(f"{API}/companies/invites/preview", json={"token": "x" * 40})
        ).status_code
        for _ in range(INVITE_TOKEN_PER_IP.max_attempts + 1)
    ]

    assert statuses[:-1] == [404] * INVITE_TOKEN_PER_IP.max_attempts
    assert statuses[-1] == 429


async def test_refreshing_a_session_cannot_be_hammered(
    client: AsyncClient, enable_limits: Callable[[], RateLimiter]
) -> None:
    enable_limits()
    statuses = [
        (
            await client.post(f"{API}/auth/refresh", headers={"X-Requested-With": "patron"})
        ).status_code
        for _ in range(REFRESH_PER_IP.max_attempts + 1)
    ]

    assert set(statuses[:-1]) == {401}
    assert statuses[-1] == 429


async def test_companies_cannot_be_made_in_bulk(
    client: AsyncClient, sender: RecordingSender, enable_limits: Callable[[], RateLimiter]
) -> None:
    recruiter = await verified_recruiter(client, sender)
    limiter = enable_limits()
    await use_up(limiter, COMPANY_CREATES_PER_USER, await my_id(client, recruiter))

    refused = await client.post(COMPANY_URL, headers=recruiter, json=GARNER)

    assert refused.status_code == 429


async def test_jobs_cannot_be_created_or_published_in_bulk(
    client: AsyncClient, sender: RecordingSender, enable_limits: Callable[[], RateLimiter]
) -> None:
    owner = await garner_owner(client, sender)
    draft = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()["id"]
    limiter = enable_limits()
    me = await my_id(client, owner)
    await use_up(limiter, JOB_CREATES_PER_USER, me)
    await use_up(limiter, JOB_PUBLISHES_PER_USER, me)

    created = await client.post(JOBS_URL, headers=owner, json=POSTING)
    published = await client.post(f"{JOBS_URL}/{draft}/publish", headers=owner, json={})

    assert created.status_code == 429
    assert published.status_code == 429


async def test_profile_saves_are_limited(
    client: AsyncClient, enable_limits: Callable[[], RateLimiter]
) -> None:
    headers, user_id = await user(client, "ali")
    limiter = enable_limits()
    await use_up(limiter, PROFILE_UPDATES_PER_USER, user_id)

    refused = await client.patch(f"{API}/profile/me", headers=headers, json={"headline": "Hi"})

    assert refused.status_code == 429


@pytest.mark.parametrize(
    ("method", "path", "extra"),
    [
        ("PUT", "/profile/me/photo", {}),
        ("PUT", "/profile/me/cv", {}),
        ("POST", "/verification/documents", {"data": {"kind": "university"}}),
    ],
)
async def test_uploads_share_one_limit(
    client: AsyncClient,
    enable_limits: Callable[[], RateLimiter],
    method: str,
    path: str,
    extra: dict,
) -> None:
    headers, user_id = await user(client, "ali")
    limiter = enable_limits()
    await use_up(limiter, UPLOADS_PER_USER, user_id)

    refused = await client.request(
        method, f"{API}{path}", headers=headers, files={"file": PNG}, **extra
    )

    assert refused.status_code == 429


async def test_a_company_logo_counts_as_an_upload(
    client: AsyncClient, sender: RecordingSender, enable_limits: Callable[[], RateLimiter]
) -> None:
    owner = await garner_owner(client, sender)
    limiter = enable_limits()
    await use_up(limiter, UPLOADS_PER_USER, await my_id(client, owner))

    refused = await client.put(f"{COMPANY_URL}/logo", headers=owner, files={"file": PNG})

    assert refused.status_code == 429


async def test_wrong_current_passwords_are_limited_and_a_right_one_starts_over(
    client: AsyncClient, enable_limits: Callable[[], RateLimiter]
) -> None:
    headers, _ = await user(client, "ali")
    enable_limits()
    url = f"{API}/auth/password/change"

    async def change(current: str, token_headers: dict):
        return await client.post(
            url,
            headers=token_headers,
            json={"current_password": current, "new_password": "newsecret456"},
        )

    for _ in range(PASSWORD_CHANGE_PER_USER.max_attempts - 1):
        assert (await change("wrong-password", headers)).status_code == 400
    changed = await change(PASSWORD, headers)
    assert changed.status_code == 200
    fresh = {"Authorization": f"Bearer {changed.json()['access_token']}"}

    # The count started over: a full set of wrong tries is allowed again.
    for _ in range(PASSWORD_CHANGE_PER_USER.max_attempts):
        assert (await change("wrong-password", fresh)).status_code == 400
    assert (await change("newsecret456", fresh)).status_code == 429


# --- the default for every other write ----------------------------------------


async def test_every_other_write_is_counted_and_reads_are_not(
    client: AsyncClient, enable_limits: Callable[[], RateLimiter]
) -> None:
    ali, ali_id = await user(client, "ali")
    sara, _ = await user(client, "sara")
    limiter = enable_limits()
    await use_up(limiter, WRITES_PER_USER, ali_id)
    read_all = f"{API}/notifications/me/read-all"

    refused = await client.post(read_all, headers=ali)
    still_reads = await client.get(f"{API}/auth/me", headers=ali)
    someone_else = await client.post(read_all, headers=sara)

    assert refused.status_code == 429
    assert still_reads.status_code == 200
    assert someone_else.status_code != 429


# --- when Redis is down --------------------------------------------------------


@pytest.fixture
async def redis_is_down() -> Callable[[], None]:
    down = Redis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.2)

    def _switch_on() -> None:
        app.dependency_overrides[get_rate_limiter] = lambda: RateLimiter(down)

    yield _switch_on
    await down.aclose()


async def test_with_redis_down_login_is_refused_but_ordinary_work_goes_on(
    client: AsyncClient, redis_is_down: Callable[[], None]
) -> None:
    headers, _ = await user(client, "ali")
    redis_is_down()

    login = await client.post(
        f"{API}/auth/login", json={"email": "ali@example.com", "password": PASSWORD}
    )
    # An ordinary change and an ordinary read are not held up by the outage.
    write = await client.post(f"{API}/notifications/me/read-all", headers=headers)
    read = await client.get(f"{API}/auth/me", headers=headers)

    assert login.status_code == 503
    assert write.status_code != 503
    assert read.status_code == 200


async def test_with_redis_down_uploads_and_invites_are_refused(
    client: AsyncClient, sender: RecordingSender, redis_is_down: Callable[[], None]
) -> None:
    owner = await garner_owner(client, sender)
    redis_is_down()

    upload = await client.put(f"{API}/profile/me/photo", headers=owner, files={"file": PNG})
    invite = await client.post(
        INVITES_URL, headers=owner, json={"email": "new@garner.com", "role": "interviewer"}
    )

    assert upload.status_code == 503
    assert invite.status_code == 503


# --- nothing is left out -------------------------------------------------------

WRITES = {"POST", "PUT", "PATCH", "DELETE"}
# Writes that need no sign-in. Each limits by address itself.
PUBLIC_WRITES = {
    ("POST", "/auth/register"),
    ("POST", "/auth/login"),
    ("POST", "/auth/refresh"),
    ("POST", "/auth/logout"),
    ("POST", "/auth/password-reset/request"),
    ("POST", "/auth/password-reset/confirm"),
    ("POST", "/companies/invites/preview"),
}


def _needs_sign_in(dependant) -> bool:
    return any(d.call is get_current_user or _needs_sign_in(d) for d in dependant.dependencies)


def _write_routes() -> dict[tuple[str, str], APIRoute]:
    """Every write route, found through each module's own router."""
    found: dict[tuple[str, str], APIRoute] = {}
    seen: set[int] = set()
    for path in sorted(Path(modules.__file__).parent.glob("*/router.py")):
        module = importlib.import_module(f"app.modules.{path.parent.name}.router")
        for router in (v for v in vars(module).values() if isinstance(v, APIRouter)):
            if id(router) in seen:
                continue
            seen.add(id(router))
            for route in router.routes:
                if isinstance(route, APIRoute):
                    for method in route.methods & WRITES:
                        found[(method, route.path)] = route
    return found


def test_every_write_is_limited_by_default_or_by_address() -> None:
    routes = _write_routes()
    served = {
        (method.upper(), path.removeprefix(API))
        for path, operations in app.openapi()["paths"].items()
        for method in operations
        if method.upper() in WRITES
    }
    # Nothing the app serves is missing from what was checked, so this cannot pass empty.
    assert set(routes) == served

    unlimited = []
    for (method, path), route in routes.items():
        if _needs_sign_in(route.dependant):
            continue  # counted against `write-user` in get_current_user
        limited_by_address = "limiter.hit(" in inspect.getsource(route.endpoint)
        if (method, path) not in PUBLIC_WRITES or not limited_by_address:
            unlimited.append(f"{method} {path}")

    assert unlimited == [], "Sign in is required for it, or add it to PUBLIC_WRITES with a limit"


# --- the docs say what the code does -------------------------------------------


def test_every_limit_is_in_the_standards_table_with_its_number() -> None:
    standards = Path(__file__).parents[3] / "docs" / "STANDARDS.md"
    text = standards.read_text(encoding="utf-8")
    limits = [v for v in vars(rate_limit).values() if isinstance(v, Limit)]

    missing = [limit.scope for limit in limits if f"| `{limit.scope}` | " not in text]
    wrong = [
        limit.scope
        for limit in limits
        if f"| `{limit.scope}` | " in text
        and f"| `{limit.scope}` | {limit.max_attempts} per " not in text
    ]

    assert missing == [], "Add it to the table in docs/STANDARDS.md 6.1"
    assert wrong == [], "The number in docs/STANDARDS.md 6.1 differs from the code"
