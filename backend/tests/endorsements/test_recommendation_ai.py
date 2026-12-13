"""Tests for POST /recommendations/{id}/ai/draft (#146): "Draft with AI"."""

import json

import pytest
from httpx import AsyncClient

from app.core.llm import UnconfiguredLLM, get_llm_client
from app.main import app
from tests.companies.helpers import garner_owner
from tests.connections.helpers import connect, user, verify
from tests.endorsements.helpers import setup
from tests.fakes import FakeLLM, RecordingSender

JOBS_URL = "/api/v1/companies/me/jobs"
REQUESTS_URL = "/api/v1/recommendations/requests"

POSTING = {
    "title": "Backend Engineer",
    "location": "Lahore",
    "work_mode": "hybrid",
    "description": "Build and run the APIs behind our payments product.",
    "requirements": "3+ years of Python and distributed systems.",
    "job_type": "full_time",
    "level": "mid",
}
DRAFT = {"recommendation": "Ali is a strong backend engineer who ships reliable APIs."}

pytestmark = pytest.mark.usefixtures("clean_ai_cache")


async def _setup(client: AsyncClient, sender: RecordingSender):
    """Garner's open job, and Ali (candidate) asking Sara (endorser, connected)."""
    owner = await garner_owner(client, sender)
    job = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    ali = await user(
        client, "ali", headline="Backend engineer", bio="I build APIs.", skills=["Python"]
    )
    sara = await user(client, "sara")
    await connect(client, ali, sara)
    request = await client.post(
        REQUESTS_URL, headers=ali[0], json={"job_id": job["id"], "endorser_id": sara[1]}
    )
    return job, ali, sara, request.json()["id"]


async def test_drafts_from_the_candidates_profile_and_the_jobs_requirements(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    _, _, sara, endorsement_id = await _setup(client, sender)
    llm.reply(DRAFT)

    response = await client.post(
        f"/api/v1/recommendations/{endorsement_id}/ai/draft", headers=sara[0]
    )

    assert response.status_code == 200
    assert response.json() == DRAFT
    assert len(llm.calls) == 1
    prompt = llm.calls[0]["user"]
    assert "Backend engineer" in prompt
    assert "Python" in prompt
    assert "distributed systems" in prompt
    # No contact details went in.
    assert "ali@example.com" not in prompt


async def test_the_note_goes_in_without_names_or_contact_details(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    posting = {**POSTING, "skills": ["Python", "Kafka"]}
    job = (await client.post(JOBS_URL, headers=owner, json=posting)).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    ali = await user(
        client, "ali", bio="Mail ali@example.com or call 0300 1234567.", skills=["python"]
    )
    sara = await user(client, "sara")
    await connect(client, ali, sara)
    request = await client.post(
        REQUESTS_URL,
        headers=ali[0],
        json={
            "job_id": job["id"],
            "endorser_id": sara[1],
            "note": "Sara, we built the payments API. - ali@example.com",
        },
    )
    llm.reply({"recommendation": "I recommend CANDIDATE_NAME. They know Python."})

    response = await client.post(
        f"/api/v1/recommendations/{request.json()['id']}/ai/draft", headers=sara[0]
    )

    profile = (await client.get(f"/api/v1/profile/{ali[1]}", headers=sara[0])).json()
    data = json.loads(llm.calls[0]["user"].removeprefix("<data>").removesuffix("</data>"))
    assert "we built the payments API" in data["candidate_note"]
    assert data["matched_skills"] == ["Python"]
    # Nothing verified in common, so nothing is claimed about how they know each other.
    assert data["verified_in_common"] == []
    prompt = llm.calls[0]["user"]
    for private in ("ali@example.com", "0300 1234567", "Sara", profile["full_name"]):
        assert private not in prompt
    # The name is put into the draft afterwards.
    assert response.json() == {
        "recommendation": f"I recommend {profile['full_name']}. They know Python."
    }


async def test_only_the_endorser_can_draft_it(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    _, ali, _, endorsement_id = await _setup(client, sender)

    response = await client.post(
        f"/api/v1/recommendations/{endorsement_id}/ai/draft", headers=ali[0]
    )

    assert response.status_code == 404
    assert llm.calls == []


async def test_a_stranger_gets_a_404_not_a_403(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    _, _, _, endorsement_id = await _setup(client, sender)
    stranger = await user(client, "zara")

    response = await client.post(
        f"/api/v1/recommendations/{endorsement_id}/ai/draft", headers=stranger[0]
    )

    assert response.status_code == 404


async def test_cannot_draft_once_already_answered(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    _, _, sara, endorsement_id = await _setup(client, sender)
    await client.post(
        f"/api/v1/recommendations/{endorsement_id}/submit",
        headers=sara[0],
        json={"recommendation": "Ali did great work on the payments API for over a year."},
    )

    response = await client.post(
        f"/api/v1/recommendations/{endorsement_id}/ai/draft", headers=sara[0]
    )

    assert response.status_code == 409
    assert llm.calls == []


async def test_a_friendly_message_when_ai_is_unavailable(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, _, sara, endorsement_id = await _setup(client, sender)
    app.dependency_overrides[get_llm_client] = UnconfiguredLLM
    try:
        response = await client.post(
            f"/api/v1/recommendations/{endorsement_id}/ai/draft", headers=sara[0]
        )
    finally:
        app.dependency_overrides.pop(get_llm_client, None)

    assert response.status_code == 503
    assert response.json()["detail"]


async def test_needs_sign_in(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/recommendations/00000000-0000-0000-0000-000000000000/ai/draft"
    )

    assert response.status_code == 401


async def test_a_referral_is_drafted_with_its_own_prompt(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    await verify(sara[1], "employer", "sara@garner.com")
    asked = await client.post(
        "/api/v1/referrals/requests",
        headers=ali[0],
        json={"job_id": job_id, "endorser_id": sara[1]},
    )
    llm.reply({"recommendation": "I am referring CANDIDATE_NAME for this role."})

    response = await client.post(
        f"/api/v1/referrals/{asked.json()['id']}/ai/draft", headers=sara[0]
    )

    assert response.status_code == 200
    profile = (await client.get(f"/api/v1/profile/{ali[1]}", headers=sara[0])).json()
    assert response.json() == {
        "recommendation": f"I am referring {profile['full_name']} for this role."
    }
    assert "write a referral" in llm.calls[0]["system"]
    data = json.loads(llm.calls[0]["user"].removeprefix("<data>").removesuffix("</data>"))
    assert data["company"] == "Garner"
    assert profile["full_name"] not in llm.calls[0]["user"]


async def test_a_note_for_a_request_can_be_drafted_without_names(
    client: AsyncClient,
    clean_users_table: None,
    clean_ai_cache: None,
    sender: RecordingSender,
    llm: FakeLLM,
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    # Free text can hold their own name: it must be taken out.
    await client.patch("/api/v1/profile/me", headers=ali[0], json={"bio": "I am Ali, a developer."})
    llm.reply({"note": "Could you recommend me for the Backend Engineer role?"})

    response = await client.post(
        "/api/v1/recommendations/requests/ai/note",
        headers=ali[0],
        json={"job_id": job_id, "endorser_id": sara[1]},
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"note": "Could you recommend me for the Backend Engineer role?"}
    sent = llm.calls[0]["user"]
    assert "Backend Engineer" in sent
    assert "Ali" not in sent and "Sara" not in sent
    assert "a developer" in sent
    # Drafting is not asking: nothing was created.
    mine = await client.get("/api/v1/recommendations?as=candidate", headers=ali[0])
    assert mine.json()["total"] == 0


async def test_no_note_is_drafted_for_a_request_you_could_not_send(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    _, job_id, ali, _ = await setup(client, sender)
    stranger = await user(client, "tariq")

    response = await client.post(
        "/api/v1/recommendations/requests/ai/note",
        headers=ali[0],
        json={"job_id": job_id, "endorser_id": stranger[1]},
    )

    assert response.status_code >= 400
    assert llm.calls == []
