"""Tests for a company's public page and its open jobs (#133)."""

import uuid

from httpx import AsyncClient

from tests.companies.helpers import COMPANY_URL, garner_owner, sign_up
from tests.fakes import RecordingSender

JOBS_URL = "/api/v1/companies/me/jobs"
BOARD_URL = "/api/v1/jobs"

POSTING = {
    "title": "Backend Engineer",
    "location": "Lahore",
    "work_mode": "hybrid",
    "description": "Build and run the APIs behind our payments product, with a small team.",
    "job_type": "full_time",
    "level": "mid",
}


async def test_anyone_signed_in_sees_only_the_public_fields(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    company = (await client.get(COMPANY_URL, headers=owner)).json()
    candidate = await sign_up(client, "ali@example.com", role="candidate")

    page = await client.get(f"/api/v1/companies/{company['id']}", headers=candidate)

    assert page.status_code == 200
    assert set(page.json()) == {
        "id",
        "name",
        "domain",
        "size",
        "industry",
        "headquarters",
        "logo_url",
        "verified_at",
    }
    assert page.json()["name"] == "Garner"
    assert page.json()["domain"] == "garner.com"


async def test_an_unknown_company_is_a_404_and_me_still_works(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)

    missing = await client.get(f"/api/v1/companies/{uuid.uuid4()}", headers=owner)
    mine = await client.get(COMPANY_URL, headers=owner)

    assert missing.status_code == 404
    # "/companies/me" isn't taken for a company id.
    assert mine.status_code == 200
    assert mine.json()["my_role"] == "owner"


async def test_the_page_needs_a_signed_in_user(client: AsyncClient) -> None:
    response = await client.get(f"/api/v1/companies/{uuid.uuid4()}")

    assert response.status_code == 401


async def test_the_board_lists_one_companys_open_jobs(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    company = (await client.get(COMPANY_URL, headers=owner)).json()
    for title in ("Open one", "Open two"):
        job = (await client.post(JOBS_URL, headers=owner, json={**POSTING, "title": title})).json()
        await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    await client.post(JOBS_URL, headers=owner, json={**POSTING, "title": "Draft"})
    candidate = await sign_up(client, "ali@example.com", role="candidate")

    theirs = await client.get(BOARD_URL, headers=candidate, params={"company_id": company["id"]})
    nobody = await client.get(
        BOARD_URL, headers=candidate, params={"company_id": str(uuid.uuid4())}
    )

    assert [job["title"] for job in theirs.json()["items"]] == ["Open two", "Open one"]
    assert theirs.json()["total"] == 2
    assert nobody.json()["total"] == 0
