"""Tests for the skills autocomplete and the counting behind it (#174, ADR 0031)."""

from collections.abc import AsyncIterator

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.core.database import engine
from app.core.rate_limit import RateLimiter
from tests.companies.helpers import garner_owner
from tests.connections.helpers import user
from tests.fakes import RecordingSender

URL = "/api/v1/skills"
PROFILE_URL = "/api/v1/profile/me"
JOBS_URL = "/api/v1/companies/me/jobs"
POSTING = {
    "title": "Backend Engineer",
    "location": "Lahore",
    "work_mode": "hybrid",
    "description": "Build and run the APIs behind our payments product, with a small team.",
    "job_type": "full_time",
    "level": "mid",
}


@pytest.fixture(autouse=True)
async def _clean_skills() -> AsyncIterator[None]:
    """Nobody owns a skill, so users' cleanup doesn't reach the table."""
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE TABLE skills"))
    yield


async def _add(client: AsyncClient, headers: dict, skills: list[str]) -> None:
    response = await client.patch(PROFILE_URL, headers=headers, json={"skills": skills})
    assert response.status_code == 200, response.text


async def _suggest(client: AsyncClient, headers: dict, q: str) -> list[str]:
    response = await client.get(URL, headers=headers, params={"q": q})
    assert response.status_code == 200, response.text
    return response.json()["items"]


async def _uses() -> dict[str, int]:
    async with engine.connect() as conn:
        rows = await conn.execute(text("SELECT key, uses FROM skills"))
    return dict(rows.all())


async def test_a_skill_is_suggested_once_two_additions_have_seen_it(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, sara = (await user(client, "ali"))[0], (await user(client, "sara"))[0]

    await _add(client, ali, ["Python", "Odd Word"])
    after_one = await _suggest(client, ali, "py")
    await _add(client, sara, ["Python"])

    assert after_one == []
    assert await _suggest(client, ali, "py") == ["Python"]
    # Used once: still not shown to anyone.
    assert await _suggest(client, ali, "odd") == []


async def test_the_search_ignores_case_and_spaces_and_ranks_by_use(
    client: AsyncClient, clean_users_table: None
) -> None:
    people = [(await user(client, name))[0] for name in ("ali", "sara", "bilal")]
    await _add(client, people[0], ["React", "Redis"])
    await _add(client, people[1], ["React", "Redis"])
    await _add(client, people[2], ["React"])

    assert await _suggest(client, people[0], "  RE ") == ["React", "Redis"]
    assert await _suggest(client, people[0], "red") == ["Redis"]


async def test_nothing_typed_or_nothing_known_gives_nothing(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")

    assert await _suggest(client, ali, "") == []
    assert await _suggest(client, ali, "   ") == []
    assert await _suggest(client, ali, "zzz") == []


async def test_wildcards_in_what_is_typed_are_just_characters(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, sara = (await user(client, "ali"))[0], (await user(client, "sara"))[0]
    await _add(client, ali, ["Python", "C_Sharp"])
    await _add(client, sara, ["Python", "C_Sharp"])

    assert await _suggest(client, ali, "%") == []
    assert await _suggest(client, ali, "_") == []
    assert await _suggest(client, ali, "c_") == ["C_Sharp"]
    assert await _suggest(client, ali, "c%") == []


async def test_saving_the_same_skills_again_does_not_make_them_popular(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")

    await _add(client, ali, ["Python"])
    await _add(client, ali, ["Python"])
    await client.patch(PROFILE_URL, headers=ali, json={"headline": "Backend developer"})
    await _add(client, ali, ["Python", "Go"])

    assert await _uses() == {"python": 1, "go": 1}


async def test_the_first_spelling_stays_and_the_key_is_lowercase(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, sara = (await user(client, "ali"))[0], (await user(client, "sara"))[0]
    await _add(client, ali, ["Node.js"])
    await _add(client, sara, ["node.JS"])

    assert await _suggest(client, ali, "node") == ["Node.js"]
    assert await _uses() == {"node.js": 2}


async def test_skills_on_a_job_count_too_but_only_what_is_new(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)

    job = (
        await client.post(JOBS_URL, headers=owner, json={**POSTING, "skills": ["Python", "Docker"]})
    ).json()
    await client.patch(
        f"{JOBS_URL}/{job['id']}", headers=owner, json={"skills": ["python", "Docker", "Go"]}
    )
    await client.patch(
        f"{JOBS_URL}/{job['id']}", headers=owner, json={"title": "Backend Engineer II"}
    )

    assert await _uses() == {"python": 1, "docker": 1, "go": 1}


async def test_a_curated_skill_is_suggested_without_any_use(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO skills (id, name, key, uses, curated)"
                " VALUES (gen_random_uuid(), 'Kubernetes', 'kubernetes', 0, true)"
            )
        )

    assert await _suggest(client, ali, "kub") == ["Kubernetes"]


async def test_at_most_ten_come_back(client: AsyncClient, clean_users_table: None) -> None:
    ali, _ = await user(client, "ali")
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO skills (id, name, key, uses, curated)"
                " SELECT gen_random_uuid(), 'Skill' || n, 'skill' || lpad(n::text, 2, '0'), 5, false"
                " FROM generate_series(1, 25) AS n"
            )
        )

    assert len(await _suggest(client, ali, "skill")) == 10


async def test_it_needs_a_signed_in_user_and_is_rate_limited(
    client: AsyncClient, clean_users_table: None, limiter: RateLimiter
) -> None:
    ali, _ = await user(client, "ali")

    signed_out = await client.get(URL, params={"q": "py"})
    statuses = [
        (await client.get(URL, headers=ali, params={"q": "py"})).status_code for _ in range(121)
    ]

    assert signed_out.status_code == 401
    assert statuses[:120] == [200] * 120
    assert statuses[120] == 429


async def test_a_too_long_search_is_refused(client: AsyncClient, clean_users_table: None) -> None:
    ali, _ = await user(client, "ali")

    response = await client.get(URL, headers=ali, params={"q": "x" * 101})

    assert response.status_code == 422
