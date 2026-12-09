"""Tests for POST /recommendations/suggestions/explain (Module 10.8): the AI's
sentence for each of the best-fit connections."""

import json

import pytest
from httpx import AsyncClient

from app.core.llm import UnconfiguredLLM, get_llm_client
from app.main import app
from tests.companies.helpers import garner_owner
from tests.connections.helpers import connect, user, verify
from tests.fakes import FakeLLM, RecordingSender

JOBS_URL = "/api/v1/companies/me/jobs"
EXPLAIN_URL = "/api/v1/recommendations/suggestions/explain"

POSTING = {
    "title": "Backend Engineer",
    "location": "Lahore",
    "work_mode": "hybrid",
    "description": "Build and run the APIs behind our payments product.",
    "job_type": "full_time",
    "level": "mid",
    "skills": ["Python", "FastAPI"],
}

pytestmark = pytest.mark.usefixtures("clean_ai_cache")


async def _setup(client: AsyncClient, sender: RecordingSender):
    """Garner's open job, and Me with Sara (a real fit) and Bilal (no fit)."""
    owner = await garner_owner(client, sender)
    job = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    me = await user(client, "me")
    bilal = await user(client, "bilal", skills=["Photoshop"])
    sara = await user(client, "sara", skills=["Python", "FastAPI"], job_title="Backend Developer")
    await connect(client, me, bilal)
    await connect(client, me, sara)
    await verify(me[1], "employer", "me@acme.io")
    await verify(sara[1], "employer", "sara@acme.io")
    return job["id"], me, sara


async def test_the_best_fit_connections_get_a_sentence_from_the_model(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    job_id, me, sara = await _setup(client, sender)
    llm.reply({"reasons": [{"n": 1, "reason": "Their Python and FastAPI work fits this role."}]})

    response = await client.post(EXPLAIN_URL, headers=me[0], params={"job_id": job_id})

    assert response.status_code == 200
    assert response.json() == {
        "items": [{"user_id": sara[1], "reason": "Their Python and FastAPI work fits this role."}]
    }
    # Only Sara is a real fit, so only she was sent.
    sent = json.loads(llm.calls[0]["user"].removeprefix("<data>").removesuffix("</data>"))
    assert [person["n"] for person in sent["people"]] == [1]
    assert sent["job"] == {"title": "Backend Engineer", "skills": ["Python", "FastAPI"]}


async def test_no_name_title_or_contact_goes_to_the_model(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    job_id, me, _ = await _setup(client, sender)
    llm.reply({"reasons": [{"n": 1, "reason": "A good fit."}]})

    await client.post(EXPLAIN_URL, headers=me[0], params={"job_id": job_id})

    prompt = llm.calls[0]["user"]
    for private in ("Sara", "Bilal", "Backend Developer", "@example.com", "@acme.io"):
        assert private not in prompt
    assert "Verified at the same employer as you" in prompt


async def test_the_same_list_is_answered_from_the_cache(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    job_id, me, _ = await _setup(client, sender)
    llm.reply({"reasons": [{"n": 1, "reason": "A good fit."}]})

    first = await client.post(EXPLAIN_URL, headers=me[0], params={"job_id": job_id})
    again = await client.post(EXPLAIN_URL, headers=me[0], params={"job_id": job_id})

    assert again.json() == first.json()
    assert len(llm.calls) == 1


async def test_a_number_the_model_made_up_or_left_out_is_ignored(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    job_id, me, _ = await _setup(client, sender)
    llm.reply({"reasons": [{"n": 7, "reason": "Someone who was never asked about."}]})

    response = await client.post(EXPLAIN_URL, headers=me[0], params={"job_id": job_id})

    assert response.json() == {"items": []}


async def test_with_no_real_fit_the_model_is_not_asked(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    job = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    me = await user(client, "me")
    await connect(client, me, await user(client, "bilal"))

    response = await client.post(EXPLAIN_URL, headers=me[0], params={"job_id": job["id"]})

    assert response.json() == {"items": []}
    assert llm.calls == []


async def test_a_friendly_message_when_ai_is_unavailable(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    job_id, me, _ = await _setup(client, sender)
    app.dependency_overrides[get_llm_client] = UnconfiguredLLM
    try:
        response = await client.post(EXPLAIN_URL, headers=me[0], params={"job_id": job_id})
    finally:
        app.dependency_overrides.pop(get_llm_client, None)

    assert response.status_code == 503


async def test_a_job_that_is_not_open_is_a_404(
    client: AsyncClient, clean_users_table: None
) -> None:
    me = await user(client, "me")

    response = await client.post(
        EXPLAIN_URL, headers=me[0], params={"job_id": "00000000-0000-0000-0000-000000000000"}
    )

    assert response.status_code == 404


async def test_needs_sign_in(client: AsyncClient) -> None:
    response = await client.post(
        EXPLAIN_URL, params={"job_id": "00000000-0000-0000-0000-000000000000"}
    )

    assert response.status_code == 401
