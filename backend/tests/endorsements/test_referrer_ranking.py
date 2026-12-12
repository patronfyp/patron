"""Referrers best-fit first, and the AI's sentence for them (Module 10.9)."""

import json

import pytest
from httpx import AsyncClient

from app.core.llm import UnconfiguredLLM, get_llm_client
from app.main import app
from tests.companies.helpers import garner_owner
from tests.connections.helpers import connect, user, verify
from tests.fakes import FakeLLM, RecordingSender

JOBS_URL = "/api/v1/companies/me/jobs"
OPTIONS_URL = "/api/v1/referrals/options"
EXPLAIN_URL = "/api/v1/referrals/options/explain"

POSTING = {
    "title": "Backend Engineer",
    "location": "Lahore",
    "work_mode": "hybrid",
    "description": "Build and run the APIs behind our payments product.",
    "job_type": "full_time",
    "level": "mid",
    "skills": ["Python", "FastAPI"],
}

pytestmark = [
    pytest.mark.usefixtures("clean_users_table", "clean_ai_cache"),
]


async def _employee(client: AsyncClient, me: tuple, name: str, **profile) -> tuple:
    """Someone connected to `me` with a verified Garner work email."""
    person = await user(client, name, **profile)
    await connect(client, me, person)
    await verify(person[1], "employer", f"{name}@garner.com")
    return person


async def _setup(client: AsyncClient, sender: RecordingSender):
    """An open job, and Ali with three Garner employees: Sara (a real fit),
    Omar (lists one skill) and Zoya (nothing known)."""
    owner = await garner_owner(client, sender)
    job = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    ali = await user(client, "ali")
    # Added in an order that is neither alphabetical nor by fit.
    zoya = await _employee(client, ali, "zoya")
    omar = await _employee(client, ali, "omar", skills=["Python"])
    sara = await _employee(
        client, ali, "sara", skills=["Python", "FastAPI"], job_title="Backend Developer"
    )
    return owner, job["id"], ali, sara, omar, zoya


async def _referrers(client: AsyncClient, me: tuple, job_id: str) -> list[dict]:
    response = await client.get(OPTIONS_URL, headers=me[0], params={"job_id": job_id})
    assert response.status_code == 200
    return response.json()["referrers"]


async def test_referrers_come_best_fit_first_with_the_reasons(
    client: AsyncClient, sender: RecordingSender
) -> None:
    _, job_id, ali, *_ = await _setup(client, sender)

    referrers = await _referrers(client, ali, job_id)

    assert [person["full_name"] for person in referrers] == ["Sara", "Omar", "Zoya"]
    sara = referrers[0]
    assert sara["best_fit"] is True
    assert sara["reasons"] == [
        "Lists 2 of the job's skills: Python, FastAPI",
        "Works as Backend Developer",
    ]
    assert referrers[1]["reasons"] == ["Lists 1 of the job's skills: Python"]
    assert referrers[2]["best_fit"] is False
    assert referrers[2]["reasons"] == []
    # What the list always had is still there.
    assert {"user_id", "full_name", "photo_url", "job_title"} <= sara.keys()


async def test_the_same_fit_stays_alphabetical(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    job = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    ali = await user(client, "ali")
    for name in ("zoya", "bilal", "sara"):
        await _employee(client, ali, name)

    referrers = await _referrers(client, ali, job["id"])

    assert [person["full_name"] for person in referrers] == ["Bilal", "Sara", "Zoya"]
    assert not any(person["best_fit"] for person in referrers)


async def test_the_best_fit_referrers_get_a_sentence_from_the_model(
    client: AsyncClient, sender: RecordingSender, llm: FakeLLM
) -> None:
    _, job_id, ali, sara, *_ = await _setup(client, sender)
    llm.reply({"reasons": [{"n": 1, "reason": "They work there and know the same stack."}]})

    response = await client.post(EXPLAIN_URL, headers=ali[0], params={"job_id": job_id})

    assert response.status_code == 200
    assert response.json() == {
        "items": [{"user_id": sara[1], "reason": "They work there and know the same stack."}]
    }
    prompt = llm.calls[0]["user"]
    data = json.loads(prompt.removeprefix("<data>").removesuffix("</data>"))
    assert data["people"] == [
        {
            "n": 1,
            "facts": [
                "Works at the company hiring for this job",
                "Lists 2 of the job's skills: Python, FastAPI",
                "Has a job title like this role's",
            ],
        }
    ]
    for private in ("Sara", "Omar", "Zoya", "Backend Developer", "@garner.com"):
        assert private not in prompt


async def test_a_company_that_takes_no_referrals_is_not_asked_about(
    client: AsyncClient, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner, job_id, ali, *_ = await _setup(client, sender)
    await client.patch("/api/v1/companies/me", headers=owner, json={"employees_can_refer": False})

    response = await client.post(EXPLAIN_URL, headers=ali[0], params={"job_id": job_id})

    assert response.json() == {"items": []}
    assert llm.calls == []


async def test_with_no_real_fit_the_model_is_not_asked(
    client: AsyncClient, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    job = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    ali = await user(client, "ali")
    await _employee(client, ali, "zoya")

    response = await client.post(EXPLAIN_URL, headers=ali[0], params={"job_id": job["id"]})

    assert response.json() == {"items": []}
    assert llm.calls == []


async def test_a_friendly_message_when_ai_is_unavailable(
    client: AsyncClient, sender: RecordingSender
) -> None:
    _, job_id, ali, *_ = await _setup(client, sender)
    app.dependency_overrides[get_llm_client] = UnconfiguredLLM
    try:
        response = await client.post(EXPLAIN_URL, headers=ali[0], params={"job_id": job_id})
    finally:
        app.dependency_overrides.pop(get_llm_client, None)

    assert response.status_code == 503


async def test_a_job_that_is_not_open_is_a_404(client: AsyncClient) -> None:
    ali = await user(client, "ali")

    response = await client.post(
        EXPLAIN_URL, headers=ali[0], params={"job_id": "00000000-0000-0000-0000-000000000000"}
    )

    assert response.status_code == 404


async def test_needs_sign_in(client: AsyncClient) -> None:
    response = await client.post(
        EXPLAIN_URL, params={"job_id": "00000000-0000-0000-0000-000000000000"}
    )

    assert response.status_code == 401
