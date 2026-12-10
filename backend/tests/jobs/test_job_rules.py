"""What a company may post (#227): no contact details or shouting, one draft or
open job per title and location, a salary that means something, and a limit on
how many a company can pile up."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import update

from app.core.database import SessionLocal
from app.modules.jobs import service
from app.modules.jobs.models import Job
from tests.companies.helpers import COMPANY_URL, GARNER, garner_owner, verified_recruiter
from tests.fakes import RecordingSender

JOBS_URL = "/api/v1/companies/me/jobs"

DRAFT = {"title": "Backend Engineer", "location": "Lahore", "work_mode": "hybrid"}
POSTING = {
    "description": "Build and run the APIs behind our payments product, with a small team.",
    "job_type": "full_time",
    "level": "mid",
}

pytestmark = pytest.mark.usefixtures("clean_users_table")


async def add(client: AsyncClient, headers: dict, **fields):
    return await client.post(JOBS_URL, headers=headers, json={**DRAFT, **fields})


async def open_job(client: AsyncClient, headers: dict, **fields) -> dict:
    job = (await add(client, headers, **POSTING, **fields)).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=headers, json={})
    return job


def problems(response) -> list[tuple[str, str]]:
    """(field, message) for each field the server refused."""
    return [(item["loc"][-1], item["msg"]) for item in response.json()["detail"]]


# --- contact details and shouting ------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("title", "Engineer hr@garner.com", "Remove an email address from the title."),
        ("title", "Engineer www.garner.com", "Remove a link from the title."),
        ("title", "Engineer 0300-1234567", "Remove a phone number from the title."),
        ("title", "URGENT HIRING", "Write the title in normal capitals"),
        ("title", "Engineer!!!", "Remove the repeated punctuation from the title."),
        ("location", "Lahore, call 0300-1234567", "Remove a phone number from the location."),
        (
            "description",
            "Email hr@garner.com to apply. " * 3,
            "Remove an email address from the description.",
        ),
        (
            "description",
            "Apply at https://garner.com/careers today. " * 3,
            "Remove a link from the description.",
        ),
        ("requirements", "Call +92 300 1234567", "Remove a phone number from the requirements."),
    ],
)
async def test_a_posting_with_contact_details_or_shouting_is_refused_with_a_clear_message(
    client: AsyncClient, sender: RecordingSender, field: str, value: str, message: str
) -> None:
    owner = await garner_owner(client, sender)

    created = await add(client, owner, **{field: value})
    job = (await add(client, owner, title="A fine role")).json()
    updated = await client.patch(f"{JOBS_URL}/{job['id']}", headers=owner, json={field: value})

    for refused in (created, updated):
        assert refused.status_code == 422
        (name, text), *_ = problems(refused)
        assert name == field
        assert text.startswith(message)
        assert "Value error" not in text


async def test_a_title_and_text_that_look_like_real_postings_go_through(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)

    created = await add(
        client,
        owner,
        title="Senior C++ and Node.js Engineer",
        location="Lahore (hybrid)",
        description="Pay is PKR 150000 - 200000 a month. You have 3-5 years of ASP.NET, 2019 - 2023.",
        requirements="Python 3.12+, ISO 27001, e.g. Django.",
    )

    assert created.status_code == 201


async def test_a_job_that_already_has_such_text_can_still_change_something_else(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    job = (await add(client, owner)).json()
    async with SessionLocal() as session:
        await session.execute(update(Job).values(description="Mail hr@garner.com " * 5))
        await session.commit()

    # Only what is sent is checked: the old text is not the recruiter's new mistake.
    changed = await client.patch(f"{JOBS_URL}/{job['id']}", headers=owner, json={"openings": 2})

    assert changed.status_code == 200


# --- duplicates -------------------------------------------------------------------


async def test_the_same_job_cannot_be_a_second_draft_and_the_answer_points_to_the_first(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    first = (await add(client, owner)).json()

    second = await add(client, owner)

    assert second.status_code == 409
    assert second.json()["existing_job_id"] == first["id"]
    assert "already has a draft" in second.json()["detail"]


async def test_capitals_and_extra_spaces_do_not_make_it_a_different_job(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    # Stored with its inner spaces and capitals, so both sides of the comparison differ.
    await add(client, owner, title="  Backend    ENGINEER ", location="LAHORE")

    for title, location in [("backend engineer", "Lahore"), ("  BACKEND   engineer ", " lahore  ")]:
        again = await add(client, owner, title=title, location=location)

        assert again.status_code == 409


async def test_another_location_or_another_company_is_not_a_duplicate(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await add(client, owner)
    acme = await verified_recruiter(client, sender, "zara@acme.com")
    await client.post(
        COMPANY_URL, headers=acme, json={**GARNER, "name": "Acme", "website": "https://acme.com"}
    )

    elsewhere = await add(client, owner, location="Karachi")
    other_company = await add(client, acme)

    assert elsewhere.status_code == 201
    assert other_company.status_code == 201


async def test_an_open_job_blocks_a_copy_but_a_closed_one_does_not(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    first = await open_job(client, owner)

    while_open = await add(client, owner)
    await client.post(f"{JOBS_URL}/{first['id']}/close", headers=owner)
    after_close = await add(client, owner)

    assert while_open.status_code == 409
    assert "this job open" in while_open.json()["detail"]
    assert after_close.status_code == 201


async def test_a_change_to_the_title_or_location_cannot_make_a_copy(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await add(client, owner)
    other = (await add(client, owner, title="Data Engineer")).json()

    into_a_copy = await client.patch(
        f"{JOBS_URL}/{other['id']}", headers=owner, json={"title": "backend engineer"}
    )
    same_values = await client.patch(
        f"{JOBS_URL}/{other['id']}", headers=owner, json={"title": "Data Engineer"}
    )

    assert into_a_copy.status_code == 409
    assert same_values.status_code == 200


async def test_a_closed_job_cannot_be_reopened_beside_its_copy(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    first = await open_job(client, owner)
    await client.post(f"{JOBS_URL}/{first['id']}/close", headers=owner)
    await add(client, owner)

    reopened = await client.post(f"{JOBS_URL}/{first['id']}/reopen", headers=owner, json={})

    assert reopened.status_code == 409
    assert "already has a draft" in reopened.json()["detail"]


async def test_clearing_the_title_is_still_a_plain_422(
    client: AsyncClient, sender: RecordingSender
) -> None:
    """The duplicate check must not trip over a null before the real message."""
    owner = await garner_owner(client, sender)
    job = (await add(client, owner)).json()

    refused = await client.patch(f"{JOBS_URL}/{job['id']}", headers=owner, json={"title": None})

    assert refused.status_code == 422


# --- salary ---------------------------------------------------------------------------


@pytest.mark.parametrize("field", ["salary_min", "salary_max"])
@pytest.mark.parametrize("value", [0, -5])
async def test_a_salary_of_nothing_is_refused(
    client: AsyncClient, sender: RecordingSender, field: str, value: int
) -> None:
    owner = await garner_owner(client, sender)

    refused = await add(client, owner, **{field: value})

    assert refused.status_code == 422
    assert problems(refused)[0][0] == field


async def test_a_very_wide_range_is_saved_with_a_warning_and_a_normal_one_has_none(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)

    wide = (await add(client, owner, salary_min=100_000, salary_max=300_001)).json()
    edge = (await add(client, owner, title="Edge", salary_min=100_000, salary_max=300_000)).json()
    only_min = (await add(client, owner, title="Min", salary_min=100_000)).json()
    shown = (await client.get(f"{JOBS_URL}/{wide['id']}", headers=owner)).json()
    listed = (await client.get(JOBS_URL, headers=owner)).json()["items"]

    assert "unusually wide" in wide["warnings"][0]
    assert edge["warnings"] == []
    assert only_min["warnings"] == []
    assert shown["warnings"] == wide["warnings"]
    assert {item["title"]: bool(item["warnings"]) for item in listed}["Backend Engineer"] is True


# --- how many a company can pile up ----------------------------------------------------


async def test_a_company_cannot_pile_up_drafts(
    client: AsyncClient, sender: RecordingSender, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "MAX_DRAFTS", 2)
    owner = await garner_owner(client, sender)
    await add(client, owner, title="One")
    two = (await add(client, owner, title="Two")).json()

    third = await add(client, owner, title="Three")
    await client.delete(f"{JOBS_URL}/{two['id']}", headers=owner)
    after_deleting = await add(client, owner, title="Three")

    assert third.status_code == 409
    assert "2 drafts already" in third.json()["detail"]
    assert after_deleting.status_code == 201


async def test_a_company_cannot_have_more_open_jobs_than_the_limit(
    client: AsyncClient, sender: RecordingSender, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "MAX_OPEN_JOBS", 2)
    owner = await garner_owner(client, sender)
    first = await open_job(client, owner, title="One")
    await open_job(client, owner, title="Two")
    three = (await add(client, owner, title="Three", **POSTING)).json()

    refused = await client.post(f"{JOBS_URL}/{three['id']}/publish", headers=owner, json={})
    await client.post(f"{JOBS_URL}/{first['id']}/close", headers=owner)
    after_closing = await client.post(f"{JOBS_URL}/{three['id']}/publish", headers=owner, json={})

    assert refused.status_code == 409
    assert "2 open jobs already" in refused.json()["detail"]
    assert after_closing.status_code == 200


async def test_an_expired_job_does_not_use_up_the_limit(
    client: AsyncClient, sender: RecordingSender, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "MAX_OPEN_JOBS", 1)
    owner = await garner_owner(client, sender)
    first = await open_job(client, owner, title="One")
    async with SessionLocal() as session:
        await session.execute(
            update(Job).values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        await session.commit()
    two = (await add(client, owner, title="Two", **POSTING)).json()

    published = await client.post(f"{JOBS_URL}/{two['id']}/publish", headers=owner, json={})
    # The old one is expired, not closed: reopening it would be a second open job.
    reopened = await client.post(f"{JOBS_URL}/{first['id']}/reopen", headers=owner, json={})

    assert published.status_code == 200
    assert reopened.status_code == 409
    assert "1 open jobs already" in reopened.json()["detail"]
