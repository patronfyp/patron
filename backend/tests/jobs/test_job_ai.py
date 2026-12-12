"""Tests for POST /companies/me/jobs/ai/description (#141): "Write with AI"."""

import pytest
from httpx import AsyncClient

from app.core.llm import UnconfiguredLLM, get_llm_client
from app.main import app
from tests.companies.helpers import garner_owner, join_garner, sign_up
from tests.fakes import FakeLLM, RecordingSender

AI_URL = "/api/v1/companies/me/jobs/ai/description"

DRAFT = {
    "description": "A detailed description of the role.",
    "requirements": "3+ years of Python.",
}

pytestmark = pytest.mark.usefixtures("clean_ai_cache")


async def test_drafts_a_description_from_the_basics(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    llm.reply(DRAFT)

    response = await client.post(
        AI_URL,
        headers=owner,
        json={
            "title": "Senior Backend Engineer",
            "level": "senior",
            "job_type": "full_time",
            "work_mode": "hybrid",
            "skills": ["Python", "FastAPI"],
            "notes": "We use Postgres and Redis.",
        },
    )

    assert response.status_code == 200
    assert response.json() == DRAFT
    assert len(llm.calls) == 1
    # The company's industry and size set the tone, but its name never goes in.
    assert '"industry"' in llm.calls[0]["user"]
    assert "Garner" not in llm.calls[0]["user"]


async def test_contact_details_in_the_notes_never_reach_the_model(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    llm.reply(DRAFT)

    await client.post(
        AI_URL,
        headers=owner,
        json={"title": "Office Manager", "notes": "Send CVs to hr@example.com or 0300 1234567."},
    )

    assert "hr@example.com" not in llm.calls[0]["user"]
    assert "1234567" not in llm.calls[0]["user"]


async def test_only_a_title_is_required(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    llm.reply(DRAFT)

    response = await client.post(AI_URL, headers=owner, json={"title": "Office Manager"})

    assert response.status_code == 200


async def test_rejects_a_blank_title(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)

    response = await client.post(AI_URL, headers=owner, json={"title": "   "})

    assert response.status_code == 422
    assert llm.calls == []


async def test_interviewers_cannot_draft_a_description(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    interviewer = await join_garner(client, owner, sender, "zara@garner.com", "interviewer")

    response = await client.post(AI_URL, headers=interviewer, json={"title": "Office Manager"})

    assert response.status_code == 403
    assert llm.calls == []


async def test_needs_a_company(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    someone = await sign_up(client, "no-company@example.com")

    response = await client.post(AI_URL, headers=someone, json={"title": "Office Manager"})

    assert response.status_code == 404


async def test_a_friendly_message_when_ai_is_unavailable(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    app.dependency_overrides[get_llm_client] = UnconfiguredLLM
    try:
        response = await client.post(AI_URL, headers=owner, json={"title": "Office Manager"})
    finally:
        app.dependency_overrides.pop(get_llm_client, None)

    assert response.status_code == 503
    assert response.json()["detail"]


async def test_the_same_details_are_answered_from_the_cache(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    llm.reply(DRAFT)
    body = {"title": "Office Manager", "skills": ["Excel"]}

    first = await client.post(AI_URL, headers=owner, json=body)
    second = await client.post(AI_URL, headers=owner, json=body)

    assert first.json() == second.json()
    assert len(llm.calls) == 1


async def test_needs_sign_in(client: AsyncClient) -> None:
    response = await client.post(AI_URL, json={"title": "Office Manager"})

    assert response.status_code == 401
