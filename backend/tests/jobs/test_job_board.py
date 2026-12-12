"""Tests for the jobs board: browse, search, filter, open and save jobs (#130, ADR 0026)."""

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import update

from app.core.database import SessionLocal
from app.core.rate_limit import RateLimiter
from app.modules.jobs.models import Job
from tests.companies.helpers import COMPANY_URL, garner_owner, sign_up, verified_recruiter
from tests.connections.helpers import count_queries
from tests.fakes import RecordingSender

JOBS_URL = "/api/v1/companies/me/jobs"
BOARD_URL = "/api/v1/jobs"
SAVED_URL = "/api/v1/jobs/saved"

DESCRIPTION = "Build and run the APIs behind our payments product, with a small team. "
POSTING = {
    "title": "Backend Engineer",
    "location": "Lahore",
    "work_mode": "hybrid",
    "description": DESCRIPTION,
    "job_type": "full_time",
    "level": "mid",
    "skills": ["Python", "FastAPI"],
}


async def _open_job(client: AsyncClient, headers: dict, **fields) -> dict:
    """Create and publish a job; return it."""
    job = (await client.post(JOBS_URL, headers=headers, json={**POSTING, **fields})).json()
    published = await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=headers, json={})
    return published.json()


async def _acme_owner(client: AsyncClient, sender: RecordingSender) -> dict:
    """A recruiter who owns a second company, Acme."""
    headers = await verified_recruiter(client, sender, "omar@acme.io")
    await client.post(
        COMPANY_URL,
        headers=headers,
        json={
            "name": "Acme Robotics",
            "website": "acme.io",
            "size": "51-200",
            "industry": "software",
            "headquarters": "Karachi",
        },
    )
    return headers


async def _board(client: AsyncClient, headers: dict, **params) -> dict:
    return (await client.get(BOARD_URL, headers=headers, params=params)).json()


def _titles(page: dict) -> list[str]:
    return [job["title"] for job in page["items"]]


async def test_the_board_shows_only_open_jobs_newest_first_with_their_company(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _open_job(client, owner, title="First")
    await _open_job(client, owner, title="Second")
    await client.post(JOBS_URL, headers=owner, json={**POSTING, "title": "Draft"})
    closed = await _open_job(client, owner, title="Closed")
    await client.post(f"{JOBS_URL}/{closed['id']}/close", headers=owner)
    expired = await _open_job(client, owner, title="Expired")
    async with SessionLocal() as session:
        await session.execute(
            update(Job)
            .where(Job.id == expired["id"])
            .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        await session.commit()
    candidate = await sign_up(client, "ali@example.com", role="candidate")

    page = await _board(client, candidate)

    assert _titles(page) == ["Second", "First"]
    assert page["total"] == 2
    card = page["items"][0]
    assert card["company"]["name"] == "Garner"
    assert card["company"]["domain"] == "garner.com"
    assert card["status"] == "open"
    assert card["saved"] is False
    # Cards leave out the long text; the detail has it.
    assert "description" not in card


async def test_the_board_pages(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    for number in range(3):
        await _open_job(client, owner, title=f"Job {number}")

    first = await _board(client, owner, limit=2)
    second = await _board(client, owner, limit=2, offset=2)
    too_many = await client.get(BOARD_URL, headers=owner, params={"limit": 51})

    assert _titles(first) + _titles(second) == ["Job 2", "Job 1", "Job 0"]
    assert first["total"] == 3
    assert too_many.status_code == 422


async def test_search_matches_title_company_or_a_skill(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    garner = await garner_owner(client, sender)
    acme = await _acme_owner(client, sender)
    await _open_job(client, garner, title="Backend Engineer", skills=["Python"])
    await _open_job(client, garner, title="Product Designer", skills=["Figma"])
    await _open_job(client, acme, title="Robot Tester", skills=["C++"])

    assert _titles(await _board(client, garner, q="backend")) == ["Backend Engineer"]
    assert _titles(await _board(client, garner, q="ROBOTICS")) == ["Robot Tester"]
    assert _titles(await _board(client, garner, q="figma")) == ["Product Designer"]
    # % and _ are plain text, not wildcards.
    assert _titles(await _board(client, garner, q="%%")) == []
    # One letter is ignored rather than matching everything slowly.
    assert (await _board(client, garner, q="e"))["total"] == 3


async def test_filters_combine(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _open_job(client, owner, title="Lahore remote", location="Lahore", work_mode="remote")
    await _open_job(
        client, owner, title="Karachi senior", location="Karachi", level="senior", skills=["Go"]
    )
    await _open_job(
        client, owner, title="Intern", location="Lahore", job_type="internship", level="intern"
    )

    assert _titles(await _board(client, owner, location="lah")) == ["Intern", "Lahore remote"]
    assert _titles(await _board(client, owner, work_mode="remote")) == ["Lahore remote"]
    assert _titles(await _board(client, owner, job_type="internship")) == ["Intern"]
    assert _titles(await _board(client, owner, level="senior")) == ["Karachi senior"]
    assert _titles(await _board(client, owner, location="Lahore", level="intern")) == ["Intern"]
    assert _titles(await _board(client, owner, location="Karachi", level="intern")) == []
    # Several values of one filter match any of them.
    assert _titles(await _board(client, owner, level=["senior", "intern"])) == [
        "Intern",
        "Karachi senior",
    ]
    assert _titles(await _board(client, owner, work_mode=["remote", "on_site"])) == [
        "Lahore remote"
    ]
    bad = await client.get(BOARD_URL, headers=owner, params={"level": "wizard"})
    assert bad.status_code == 422


async def test_skills_filter_matches_any_and_ignores_case(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _open_job(client, owner, title="Python", skills=["Python", "SQL"])
    await _open_job(client, owner, title="React", skills=["React"])
    await _open_job(client, owner, title="Go", skills=["Go"])

    page = await _board(client, owner, skills=["python", "REACT"])

    assert _titles(page) == ["React", "Python"]


async def test_salary_filter_keeps_overlapping_ranges_only(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _open_job(client, owner, title="100-200", salary_min=100_000, salary_max=200_000)
    await _open_job(client, owner, title="300-400", salary_min=300_000, salary_max=400_000)
    await _open_job(client, owner, title="From 250", salary_min=250_000)
    await _open_job(client, owner, title="No salary")

    page = await _board(client, owner, salary_min=150_000, salary_max=260_000)
    floor = await _board(client, owner, salary_min=350_000)

    assert _titles(page) == ["From 250", "100-200"]
    assert _titles(floor) == ["From 250", "300-400"]


async def test_a_job_opens_for_anyone_while_open_and_for_its_company_always(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    garner = await garner_owner(client, sender)
    acme = await _acme_owner(client, sender)
    candidate = await sign_up(client, "ali@example.com", role="candidate")
    job = await _open_job(client, garner)
    draft = (
        await client.post(JOBS_URL, headers=garner, json={**POSTING, "title": "Draft role"})
    ).json()

    seen = await client.get(f"{BOARD_URL}/{job['id']}", headers=candidate)
    await client.post(f"{JOBS_URL}/{job['id']}/close", headers=garner)
    closed_for_candidate = await client.get(f"{BOARD_URL}/{job['id']}", headers=candidate)
    closed_for_acme = await client.get(f"{BOARD_URL}/{job['id']}", headers=acme)
    closed_for_garner = await client.get(f"{BOARD_URL}/{job['id']}", headers=garner)
    draft_for_candidate = await client.get(f"{BOARD_URL}/{draft['id']}", headers=candidate)

    assert seen.status_code == 200
    assert seen.json()["description"] == DESCRIPTION.strip()
    assert seen.json()["company"]["name"] == "Garner"
    assert closed_for_candidate.status_code == 404
    assert closed_for_acme.status_code == 404
    assert closed_for_garner.json()["status"] == "closed"
    assert draft_for_candidate.status_code == 404


async def test_saving_and_unsaving(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    first = await _open_job(client, owner, title="First")
    second = await _open_job(client, owner, title="Second")
    candidate = await sign_up(client, "ali@example.com", role="candidate")

    saved = await client.put(f"{BOARD_URL}/{first['id']}/save", headers=candidate)
    again = await client.put(f"{BOARD_URL}/{first['id']}/save", headers=candidate)
    await client.put(f"{BOARD_URL}/{second['id']}/save", headers=candidate)
    board = await _board(client, candidate)
    detail = await client.get(f"{BOARD_URL}/{first['id']}", headers=candidate)
    mine = (await client.get(SAVED_URL, headers=candidate)).json()
    theirs = (await client.get(SAVED_URL, headers=owner)).json()

    assert saved.status_code == 204
    assert again.status_code == 204
    assert {job["title"]: job["saved"] for job in board["items"]} == {
        "First": True,
        "Second": True,
    }
    assert detail.json()["saved"] is True
    # Last saved first; someone else's saves are their own.
    assert _titles(mine) == ["Second", "First"]
    assert mine["total"] == 2
    assert theirs["total"] == 0

    unsaved = await client.delete(f"{BOARD_URL}/{first['id']}/save", headers=candidate)
    unsaved_again = await client.delete(f"{BOARD_URL}/{first['id']}/save", headers=candidate)

    assert unsaved.status_code == 204
    assert unsaved_again.status_code == 204
    assert _titles((await client.get(SAVED_URL, headers=candidate)).json()) == ["Second"]


async def test_only_open_jobs_can_be_saved_but_saved_ones_stay_when_closed(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    job = await _open_job(client, owner)
    draft = (
        await client.post(JOBS_URL, headers=owner, json={**POSTING, "title": "Draft role"})
    ).json()
    candidate = await sign_up(client, "ali@example.com", role="candidate")

    draft_save = await client.put(f"{BOARD_URL}/{draft['id']}/save", headers=candidate)
    await client.put(f"{BOARD_URL}/{job['id']}/save", headers=candidate)
    await client.post(f"{JOBS_URL}/{job['id']}/close", headers=owner)
    mine = (await client.get(SAVED_URL, headers=candidate)).json()

    assert draft_save.status_code == 404
    assert mine["items"][0]["status"] == "closed"


async def test_the_board_runs_the_same_queries_for_any_page_size(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    garner = await garner_owner(client, sender)
    acme = await _acme_owner(client, sender)
    await _open_job(client, garner)
    candidate = await sign_up(client, "ali@example.com", role="candidate")
    one = await count_queries(client, BOARD_URL, candidate)
    for number in range(6):
        job = await _open_job(client, garner if number % 2 else acme, title=f"Job {number}")
        await client.put(f"{BOARD_URL}/{job['id']}/save", headers=candidate)

    seven = await count_queries(client, BOARD_URL, candidate)
    saved = await count_queries(client, SAVED_URL, candidate)

    assert seven == one
    assert saved == one


async def test_board_searches_are_rate_limited(
    client: AsyncClient, clean_users_table: None, limiter: RateLimiter
) -> None:
    candidate = await sign_up(client, "ali@example.com", role="candidate")

    statuses = [
        (await client.get(BOARD_URL, headers=candidate, params={"q": "python"})).status_code
        for _ in range(61)
    ]

    assert statuses[:60] == [200] * 60
    assert statuses[60] == 429


async def test_the_board_needs_a_signed_in_user(client: AsyncClient) -> None:
    response = await client.get(BOARD_URL)

    assert response.status_code == 401
