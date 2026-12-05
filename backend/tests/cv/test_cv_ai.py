"""Tests for the CV Builder's AI helpers: improve a passage, tailor for a job
(#171, ADR 0027, ADR 0030 decision 13)."""

import json

import pytest
from httpx import AsyncClient

from app.core.llm import UnconfiguredLLM, get_llm_client
from app.core.rate_limit import AI_PER_USER, RateLimiter
from app.main import app
from tests.companies.helpers import garner_owner
from tests.connections.helpers import user
from tests.fakes import FakeLLM, RecordingSender

CVS = "/api/v1/cvs"
JOBS_URL = "/api/v1/companies/me/jobs"
POSTING = {
    "title": "Backend Engineer",
    "location": "Lahore",
    "work_mode": "hybrid",
    "description": "Build and run the APIs behind our payments product, with a small team.",
    "requirements": "Two years of Python in production.",
    "job_type": "full_time",
    "level": "mid",
    "skills": ["Python", "FastAPI", "PostgreSQL"],
}
DATA = {
    "basics": {
        "full_name": "Ali Khan",
        "email": "ali@example.com",
        "phone": "+923001234567",
        "links": ["github.com/ali-khan"],
        "headline": "Backend developer",
    },
    "summary": "I work on APIs and like clean code.",
    "skills": ["Python"],
    "experience": [
        {
            "title": "Software Engineer",
            "organisation": "Garner",
            "bullets": ["Wrote endpoints for the payments service in FastAPI"],
        }
    ],
}
ADVICE = {
    "summary": "Backend developer who builds payment APIs in Python.",
    "skills_to_add": ["FastAPI", "Kubernetes", "python"],
    "suggestions": ["Bring the payments work to the top."],
}

pytestmark = pytest.mark.usefixtures("clean_ai_cache")


async def _cv(client: AsyncClient, headers: dict) -> dict:
    cv = (await client.post(CVS, headers=headers, json={"name": "CV", "prefill": False})).json()
    saved = await client.put(
        f"{CVS}/{cv['id']}", headers=headers, json={"version": 1, "data": {**cv["data"], **DATA}}
    )
    return saved.json()


async def _job(client: AsyncClient, sender: RecordingSender, **fields) -> str:
    owner = await garner_owner(client, sender)
    job = (await client.post(JOBS_URL, headers=owner, json={**POSTING, **fields})).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    return job["id"]


async def test_the_summary_is_rewritten_and_nothing_is_saved(
    client: AsyncClient, clean_users_table: None, llm: FakeLLM
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali)
    llm.reply({"text": "Backend developer focused on clean, reliable APIs."})

    response = await client.post(
        f"{CVS}/{cv['id']}/ai/improve",
        headers=ali,
        json={"part": "summary", "text": DATA["summary"]},
    )
    after = (await client.get(f"{CVS}/{cv['id']}", headers=ali)).json()

    assert response.status_code == 200
    assert response.json() == {"text": "Backend developer focused on clean, reliable APIs."}
    assert after["data"]["summary"] == DATA["summary"]
    assert after["version"] == cv["version"]
    assert "professional summary" in llm.calls[0]["system"]
    assert DATA["summary"] in llm.calls[0]["user"]


async def test_a_bullet_rewrite_must_fit_a_bullet(
    client: AsyncClient, clean_users_table: None, llm: FakeLLM
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali)
    # Too long twice: the schema check fails, the one retry fails, so 503.
    llm.reply({"text": "x" * 301}, {"text": "y" * 301})

    response = await client.post(
        f"{CVS}/{cv['id']}/ai/improve",
        headers=ali,
        json={"part": "bullet", "text": "Wrote endpoints for payments"},
    )

    assert response.status_code == 503
    assert response.json()["code"] == "ai_unavailable"
    assert len(llm.calls) == 2


async def test_what_can_be_sent_to_improve_is_checked(
    client: AsyncClient, clean_users_table: None, llm: FakeLLM
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali)
    url = f"{CVS}/{cv['id']}/ai/improve"

    too_short = await client.post(url, headers=ali, json={"part": "summary", "text": "Hi"})
    long_bullet = await client.post(url, headers=ali, json={"part": "bullet", "text": "x" * 301})
    unknown_part = await client.post(url, headers=ali, json={"part": "title", "text": "x" * 20})
    a_prompt = await client.post(
        url, headers=ali, json={"part": "summary", "text": "x" * 20, "prompt": "Say hi"}
    )

    assert [r.status_code for r in (too_short, long_bullet, unknown_part, a_prompt)] == [422] * 4
    assert llm.calls == []


async def test_tailoring_gives_the_cv_score_and_checked_advice(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    job_id = await _job(client, sender)
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali)
    llm.reply(ADVICE)

    response = await client.post(
        f"{CVS}/{cv['id']}/ai/tailor", headers=ali, json={"job_id": job_id}
    )

    assert response.status_code == 200
    body = response.json()
    # Scored from the CV's skills: one of three (20 of 60); no preferences given.
    assert body["match"] == 33
    assert body["matched_skills"] == ["Python"]
    assert body["missing_skills"] == ["FastAPI", "PostgreSQL"]
    assert body["advice"]["summary"] == ADVICE["summary"]
    # Kubernetes isn't in the job; Python is already on the CV.
    assert body["advice"]["skills_to_add"] == ["FastAPI"]
    assert body["advice"]["suggestions"] == ADVICE["suggestions"]


async def test_no_name_email_phone_or_links_reach_the_model(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    job_id = await _job(client, sender)
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali)
    llm.reply(ADVICE, {"text": "A summary that is long enough."})

    await client.post(f"{CVS}/{cv['id']}/ai/tailor", headers=ali, json={"job_id": job_id})
    await client.post(
        f"{CVS}/{cv['id']}/ai/improve", headers=ali, json={"part": "summary", "text": "x" * 20}
    )

    assert len(llm.calls) == 2
    for call in llm.calls:
        sent = call["system"] + call["user"]
        for private in ("Ali Khan", "ali@example.com", "+923001234567", "github.com/ali-khan"):
            assert private not in sent
    tailor_data = json.loads(llm.calls[0]["user"].split("<data>")[1].split("</data>")[0])
    assert tailor_data["cv"]["skills"] == ["Python"]
    assert tailor_data["job"]["title"] == "Backend Engineer"


async def test_with_the_ai_down_the_score_still_comes_back(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    job_id = await _job(client, sender)
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali)
    app.dependency_overrides[get_llm_client] = UnconfiguredLLM
    try:
        tailor = await client.post(
            f"{CVS}/{cv['id']}/ai/tailor", headers=ali, json={"job_id": job_id}
        )
        improve = await client.post(
            f"{CVS}/{cv['id']}/ai/improve", headers=ali, json={"part": "summary", "text": "x" * 20}
        )
    finally:
        app.dependency_overrides.pop(get_llm_client, None)

    assert tailor.status_code == 200
    assert tailor.json()["match"] == 33
    assert tailor.json()["advice"] is None
    assert improve.status_code == 503


async def test_a_cv_with_no_skills_has_no_score(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    job_id = await _job(client, sender)
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali)
    await client.put(
        f"{CVS}/{cv['id']}",
        headers=ali,
        json={"version": cv["version"], "data": {**cv["data"], "skills": []}},
    )
    llm.reply(ADVICE)

    body = (
        await client.post(f"{CVS}/{cv['id']}/ai/tailor", headers=ali, json={"job_id": job_id})
    ).json()

    assert body["match"] is None
    assert body["advice"]["skills_to_add"] == ["FastAPI", "Python"]


async def test_only_my_cv_and_only_a_job_i_can_see(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    draft = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()["id"]
    ali, _ = await user(client, "ali")
    sara, _ = await user(client, "sara")
    cv = await _cv(client, ali)

    other_cv = await client.post(
        f"{CVS}/{cv['id']}/ai/improve", headers=sara, json={"part": "summary", "text": "x" * 20}
    )
    draft_job = await client.post(
        f"{CVS}/{cv['id']}/ai/tailor", headers=ali, json={"job_id": draft}
    )
    signed_out = await client.post(f"{CVS}/{cv['id']}/ai/tailor", json={"job_id": draft})

    assert other_cv.status_code == 404
    assert draft_job.status_code == 404
    assert signed_out.status_code == 401
    assert llm.calls == []


async def test_the_ai_limit_applies_and_the_same_question_is_free(
    client: AsyncClient, clean_users_table: None, llm: FakeLLM, limiter: RateLimiter
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali)
    url = f"{CVS}/{cv['id']}/ai/improve"
    llm.reply({"text": "A rewritten summary."})

    first = await client.post(url, headers=ali, json={"part": "summary", "text": "x" * 20})
    for _ in range(AI_PER_USER.max_attempts + 2):
        again = await client.post(url, headers=ali, json={"part": "summary", "text": "x" * 20})
    for number in range(AI_PER_USER.max_attempts):
        last = await client.post(
            url, headers=ali, json={"part": "summary", "text": f"{'y' * 20} {number}"}
        )

    assert first.status_code == 200
    assert again.status_code == 200  # cached: never counted
    assert last.status_code == 429
