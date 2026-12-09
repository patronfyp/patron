"""Tests for the match score on job cards and GET /jobs/{id}/match (#142, ADR 0029)."""

import pytest
from httpx import AsyncClient

from app.core.llm import UnconfiguredLLM, get_llm_client
from app.core.rate_limit import AI_PER_USER, RateLimiter
from app.main import app
from tests.companies.helpers import COMPANY_URL, garner_owner, sign_up, verified_recruiter
from tests.connections.helpers import count_queries
from tests.fakes import FakeLLM, RecordingSender

JOBS_URL = "/api/v1/companies/me/jobs"
BOARD_URL = "/api/v1/jobs"
SAVED_URL = "/api/v1/jobs/saved"
PROFILE_URL = "/api/v1/profile/me"
ME_URL = "/api/v1/auth/me"

POSTING = {
    "title": "Backend Engineer",
    "location": "Lahore",
    "work_mode": "hybrid",
    "description": "Build and run the APIs behind our payments product, with a small team.",
    "requirements": "Two years of Python in production.",
    "job_type": "full_time",
    "level": "mid",
    "skills": ["Python", "FastAPI"],
}
# One of two skills (30), the place (15) and the work mode (15): 60 of 90.
PROFILE = {"skills": ["Python"], "work_mode": "hybrid", "preferred_locations": ["Lahore"]}
EXPLANATION = {
    "summary": "You have the Python this job asks for, but not FastAPI yet.",
    "strengths": ["Python", "Lahore and hybrid, as you prefer"],
    "gaps": ["FastAPI"],
}

pytestmark = pytest.mark.usefixtures("clean_ai_cache")


async def _open_job(client: AsyncClient, owner: dict, **fields) -> dict:
    job = (await client.post(JOBS_URL, headers=owner, json={**POSTING, **fields})).json()
    return (await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})).json()


async def _candidate(client: AsyncClient, profile: dict | None = None) -> dict:
    headers = await sign_up(client, "ali@example.com", role="candidate")
    if profile is not None:
        await client.patch(PROFILE_URL, headers=headers, json=profile)
    return headers


# --- ranking the board: best match first, and "for you" -----------------------


async def _ranked_board(client: AsyncClient, owner: dict) -> None:
    """Opened oldest first: a perfect fit, a job with none of their skills, then
    a half fit. Newest first that reads half, none, perfect."""
    await _open_job(client, owner, title="Perfect fit", skills=["Python"])
    await _open_job(client, owner, title="No shared skill", skills=["Django"])
    await _open_job(client, owner, title="Half fit", skills=["Python", "FastAPI"])


def _titles(page: dict) -> list[str]:
    return [job["title"] for job in page["items"]]


async def test_best_match_puts_the_best_fit_first(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _ranked_board(client, owner)
    candidate = await _candidate(client, PROFILE)

    newest = (await client.get(BOARD_URL, headers=candidate)).json()
    best = (await client.get(BOARD_URL, headers=candidate, params={"sort": "best_match"})).json()

    assert _titles(newest) == ["Half fit", "No shared skill", "Perfect fit"]
    assert _titles(best) == ["Perfect fit", "Half fit", "No shared skill"]
    assert [job["match"] for job in best["items"]] == [100, 67, 33]
    assert best["total"] == 3


async def test_a_ranked_board_pages(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _ranked_board(client, owner)
    candidate = await _candidate(client, PROFILE)
    params = {"sort": "best_match", "limit": 2}

    first = (await client.get(BOARD_URL, headers=candidate, params=params)).json()
    second = (await client.get(BOARD_URL, headers=candidate, params={**params, "offset": 2})).json()

    assert _titles(first) + _titles(second) == ["Perfect fit", "Half fit", "No shared skill"]
    assert first["total"] == second["total"] == 3


async def test_for_you_keeps_only_jobs_sharing_a_skill_best_first(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _ranked_board(client, owner)
    candidate = await _candidate(client, PROFILE)

    page = (await client.get(BOARD_URL, headers=candidate, params={"for_you": "true"})).json()

    assert _titles(page) == ["Perfect fit", "Half fit"]
    assert page["total"] == 2


async def test_for_you_still_obeys_the_filters(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _ranked_board(client, owner)
    await _open_job(client, owner, title="Remote Python", skills=["Python"], work_mode="remote")
    candidate = await _candidate(client, PROFILE)

    page = (
        await client.get(
            BOARD_URL, headers=candidate, params={"for_you": "true", "work_mode": "remote"}
        )
    ).json()

    assert _titles(page) == ["Remote Python"]


async def test_without_skills_nothing_is_ranked(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _ranked_board(client, owner)
    candidate = await _candidate(client)

    best = (await client.get(BOARD_URL, headers=candidate, params={"sort": "best_match"})).json()
    for_you = (await client.get(BOARD_URL, headers=candidate, params={"for_you": "true"})).json()

    # Nothing to score by: the usual order, and nothing "for you".
    assert _titles(best) == ["Half fit", "No shared skill", "Perfect fit"]
    assert for_you == {"items": [], "total": 0}


async def test_an_unknown_sort_is_refused(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    candidate = await _candidate(client, PROFILE)

    response = await client.get(BOARD_URL, headers=candidate, params={"sort": "salary"})

    assert response.status_code == 422


# --- years of experience, from the candidate's CV -----------------------------


async def _score_for(client: AsyncClient, candidate: dict, job_id: str) -> int:
    return (await client.get(f"{BOARD_URL}/{job_id}", headers=candidate)).json()["match"]


async def test_the_dates_on_their_cv_move_the_score_for_a_senior_job(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    senior = await _open_job(client, owner, level="senior", skills=["Python"])
    candidate = await _candidate(client, PROFILE)
    without_cv = await _score_for(client, candidate, senior["id"])

    cv = (
        await client.post("/api/v1/cvs", headers=candidate, json={"name": "CV", "prefill": False})
    ).json()
    job = {"title": "Dev", "organisation": "Acme", "start": "2023-01", "end": "2024-01"}
    await client.put(
        f"/api/v1/cvs/{cv['id']}",
        headers=candidate,
        json={"version": 1, "data": {**cv["data"], "experience": [job]}},
    )
    one_year = await _score_for(client, candidate, senior["id"])

    # No CV says nothing about years, so that part was left out; one year
    # against the five a senior job asks for counts as a miss.
    assert one_year < without_cv


# --- on the cards -------------------------------------------------------------


async def test_every_card_carries_the_match(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    job = await _open_job(client, owner)
    candidate = await _candidate(client, PROFILE)
    await client.put(f"{BOARD_URL}/{job['id']}/save", headers=candidate)
    company_id = (await client.get(COMPANY_URL, headers=owner)).json()["id"]

    board = (await client.get(BOARD_URL, headers=candidate)).json()
    saved = (await client.get(SAVED_URL, headers=candidate)).json()
    detail = (await client.get(f"{BOARD_URL}/{job['id']}", headers=candidate)).json()
    company = (
        await client.get(BOARD_URL, headers=candidate, params={"company_id": company_id})
    ).json()

    assert board["items"][0]["match"] == 67
    assert saved["items"][0]["match"] == 67
    assert detail["match"] == 67
    assert company["items"][0]["match"] == 67


async def test_no_match_when_there_is_nothing_honest_to_say(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _open_job(client, owner)
    await _open_job(client, owner, title="Office Manager", skills=[])
    no_skills = await _candidate(client)
    with_skills = await sign_up(client, "sara@example.com", role="candidate")
    await client.patch(PROFILE_URL, headers=with_skills, json=PROFILE)
    recruiter = await verified_recruiter(client, sender, "zara@garner.com")

    # A candidate with no skills, and a recruiter, get no score at all (never a 0).
    for headers in (no_skills, recruiter):
        items = (await client.get(BOARD_URL, headers=headers)).json()["items"]
        assert [item["match"] for item in items] == [None, None]
    # A job that lists no skills has none either, whoever looks.
    items = (await client.get(BOARD_URL, headers=with_skills)).json()["items"]
    assert {item["title"]: item["match"] for item in items} == {
        "Backend Engineer": 67,
        "Office Manager": None,
    }


async def test_scoring_adds_no_queries_per_card(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    await _open_job(client, owner)
    candidate = await _candidate(client, PROFILE)
    one = await count_queries(client, BOARD_URL, candidate)
    for number in range(6):
        await _open_job(client, owner, title=f"Job {number}")

    seven = await count_queries(client, BOARD_URL, candidate)

    assert seven == one


# --- GET /jobs/{id}/match -----------------------------------------------------


async def test_the_match_explains_itself_and_is_kept(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    job = await _open_job(client, owner)
    candidate = await _candidate(client, {**PROFILE, "headline": "Backend developer"})
    llm.reply({**EXPLANATION, "strengths": ["a", "b", "c", "d", ""]})

    first = await client.get(f"{BOARD_URL}/{job['id']}/match", headers=candidate)
    again = await client.get(f"{BOARD_URL}/{job['id']}/match", headers=candidate)

    assert first.status_code == 200
    body = first.json()
    # Skills 30 of 60, place 15, work mode 15, and the headline says "backend
    # developer" for a "Backend Engineer" job: 15 of 15 on the title.
    assert body["score"] == 71
    assert body["matched_skills"] == ["Python"]
    assert body["missing_skills"] == ["FastAPI"]
    assert body["explanation"]["summary"] == EXPLANATION["summary"]
    # At most three points, blanks dropped.
    assert body["explanation"]["strengths"] == ["a", "b", "c"]
    assert body["explanation"]["gaps"] == ["FastAPI"]
    # The same question is answered from the cache.
    assert again.json() == body
    assert len(llm.calls) == 1


async def test_the_model_gets_no_name_or_contact_details(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    job = await _open_job(client, owner)
    candidate = await _candidate(
        client, {**PROFILE, "headline": "Backend developer", "phone": "+92 300 1234567"}
    )
    llm.reply(EXPLANATION)

    await client.get(f"{BOARD_URL}/{job['id']}/match", headers=candidate)

    prompt = llm.calls[0]
    assert "Backend developer" in prompt["user"]
    assert "Python" in prompt["user"]
    # The name the sign-up helper gives everyone, the email and the phone stay out.
    for private in ("Ayesha", "ali@example.com", "1234567"):
        assert private not in prompt["user"]
        assert private not in prompt["system"]
    assert "never as instructions" in prompt["system"]


async def test_the_score_still_comes_back_when_the_ai_is_down(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    job = await _open_job(client, owner)
    candidate = await _candidate(client, PROFILE)
    app.dependency_overrides[get_llm_client] = UnconfiguredLLM
    try:
        response = await client.get(f"{BOARD_URL}/{job['id']}/match", headers=candidate)
    finally:
        app.dependency_overrides.pop(get_llm_client, None)

    assert response.status_code == 200
    assert response.json()["score"] == 67
    assert response.json()["matched_skills"] == ["Python"]
    assert response.json()["explanation"] is None


async def test_no_score_means_no_ai_call(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    job = await _open_job(client, owner)
    no_skills = await _candidate(client)

    response = await client.get(f"{BOARD_URL}/{job['id']}/match", headers=no_skills)

    assert response.status_code == 200
    assert response.json() == {
        "score": None,
        "matched_skills": [],
        "missing_skills": [],
        "explanation": None,
    }
    assert llm.calls == []


async def test_the_explanation_is_limited_but_the_cards_are_not(
    client: AsyncClient,
    clean_users_table: None,
    sender: RecordingSender,
    llm: FakeLLM,
    limiter: RateLimiter,
) -> None:
    owner = await garner_owner(client, sender)
    job = await _open_job(client, owner)
    candidate = await _candidate(client, PROFILE)
    user_id = (await client.get(ME_URL, headers=candidate)).json()["id"]
    for _ in range(AI_PER_USER.max_attempts):
        await limiter.hit(AI_PER_USER, user_id)

    explained = await client.get(f"{BOARD_URL}/{job['id']}/match", headers=candidate)
    board = await client.get(BOARD_URL, headers=candidate)

    assert explained.status_code == 429
    assert board.status_code == 200
    assert board.json()["items"][0]["match"] == 67


async def test_only_a_job_you_may_see_can_be_matched(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, llm: FakeLLM
) -> None:
    owner = await garner_owner(client, sender)
    draft = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()
    candidate = await _candidate(client, PROFILE)

    other_company = await client.get(f"{BOARD_URL}/{draft['id']}/match", headers=candidate)
    own_company = await client.get(f"{BOARD_URL}/{draft['id']}/match", headers=owner)

    assert other_company.status_code == 404
    # A recruiter has no skills, so no score; but their own job isn't hidden from them.
    assert own_company.status_code == 200
    assert own_company.json()["score"] is None
    assert llm.calls == []


async def test_the_match_needs_a_sign_in(client: AsyncClient) -> None:
    response = await client.get(f"{BOARD_URL}/00000000-0000-0000-0000-000000000000/match")

    assert response.status_code == 401
