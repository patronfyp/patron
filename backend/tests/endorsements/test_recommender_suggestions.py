"""Tests for GET /recommendations/suggestions (Module 10.8): who to ask."""

from httpx import AsyncClient

from app.modules.endorsements import fit
from app.modules.verification.models import VerificationKind
from tests.companies.helpers import garner_owner
from tests.connections.helpers import connect, count_queries, user, verify
from tests.fakes import RecordingSender

JOBS_URL = "/api/v1/companies/me/jobs"
SUGGEST_URL = "/api/v1/recommendations/suggestions"

POSTING = {
    "title": "Backend Engineer",
    "location": "Lahore",
    "work_mode": "hybrid",
    "description": "Build and run the APIs behind our payments product.",
    "job_type": "full_time",
    "level": "mid",
    "skills": ["Python", "FastAPI"],
}


async def _open_job(client: AsyncClient, sender: RecordingSender) -> str:
    owner = await garner_owner(client, sender)
    job = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    return job["id"]


async def _suggestions(client: AsyncClient, headers: dict, job_id: str, **params) -> dict:
    response = await client.get(SUGGEST_URL, headers=headers, params={"job_id": job_id, **params})
    assert response.status_code == 200
    return response.json()


def _names(page: dict) -> list[str]:
    return [item["person"]["full_name"] for item in page["items"]]


# --- the rules, without a database -------------------------------------------


def _fit(**changes) -> fit.Fit:
    fields = {
        "job_title": "Backend Engineer",
        "job_skills": ["Python", "FastAPI"],
        "skills": [],
        "title": None,
        "shared": set(),
    }
    return fit.fit(**{**fields, **changes})


def test_someone_who_knows_the_work_and_the_candidate_scores_highest() -> None:
    everything = _fit(
        skills=["python", "FastAPI"],
        title="Senior Backend Developer",
        shared={VerificationKind.EMPLOYER, VerificationKind.UNIVERSITY},
    )

    assert everything.score == 100
    assert everything.reasons == [
        "Lists 2 of the job's skills: Python, FastAPI",
        "Works as Senior Backend Developer",
        "Verified at the same employer as you",
        "Verified at the same university as you",
    ]


def test_a_part_with_no_data_is_left_out_not_counted_as_a_miss() -> None:
    # Skills and title unknown: only the two ties count, and one of them is shared.
    assert _fit(shared={VerificationKind.EMPLOYER}).score == 63  # 25 of 40


def test_nothing_in_common_scores_zero_with_no_reasons() -> None:
    found = _fit(skills=["Photoshop"], title="Graphic Designer")

    assert found.score == 0
    assert found.reasons == []


def test_the_same_skill_spelled_another_way_counts() -> None:
    assert _fit(skills=["Fast API"]).reasons == ["Lists 1 of the job's skills: FastAPI"]
    assert _fit(skills=["fastapi"]).reasons == ["Lists 1 of the job's skills: FastAPI"]
    # A short name that is not an alias is not guessed at.
    assert _fit(skills=["py"]).reasons == []


# --- the endpoint ------------------------------------------------------------


async def test_the_best_recommender_comes_first_with_the_reasons(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    job_id = await _open_job(client, sender)
    me = await user(client, "me")
    # Newest connection last: the order must come from the fit, not from that.
    bilal = await user(client, "bilal", skills=["Photoshop"])
    sara = await user(client, "sara", skills=["Python", "FastAPI"], job_title="Backend Developer")
    zara = await user(client, "zara", skills=["Python"])
    for other in (bilal, sara, zara):
        await connect(client, me, other)
    await verify(me[1], "employer", "me@acme.io")
    await verify(sara[1], "employer", "sara@acme.io")

    page = await _suggestions(client, me[0], job_id)

    assert _names(page) == ["Sara", "Zara", "Bilal"]
    first = page["items"][0]
    assert first["best_fit"] is True
    assert first["reasons"] == [
        "Lists 2 of the job's skills: Python, FastAPI",
        "Works as Backend Developer",
        "Verified at the same employer as you",
    ]
    assert page["items"][2]["best_fit"] is False
    assert page["items"][2]["reasons"] == []
    assert page["total"] == 3


async def test_the_tag_goes_only_to_a_real_fit(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    job_id = await _open_job(client, sender)
    me = await user(client, "me")
    other = await user(client, "bilal")
    await connect(client, me, other)

    page = await _suggestions(client, me[0], job_id)

    # Nothing is known about them and nothing is shared: no tag.
    assert page["items"][0]["best_fit"] is False


async def test_a_search_narrows_the_list(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    job_id = await _open_job(client, sender)
    me = await user(client, "me")
    for name in ("bilal", "sara"):
        await connect(client, me, await user(client, name))

    page = await _suggestions(client, me[0], job_id, q="sar")

    assert _names(page) == ["Sara"]


async def test_only_connections_are_suggested(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    job_id = await _open_job(client, sender)
    me = await user(client, "me")
    await user(client, "stranger", skills=["Python", "FastAPI"])

    assert (await _suggestions(client, me[0], job_id)) == {"items": [], "total": 0}


async def test_the_queries_do_not_grow_with_the_connections(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    job_id = await _open_job(client, sender)
    me = await user(client, "me")
    await connect(client, me, await user(client, "bilal"))
    one = await count_queries(client, SUGGEST_URL, me[0], job_id=job_id)
    for name in ("sara", "zara", "omar"):
        await connect(client, me, await user(client, name))

    four = await count_queries(client, SUGGEST_URL, me[0], job_id=job_id)

    assert four == one


async def test_a_job_that_is_not_open_is_a_404(
    client: AsyncClient, clean_users_table: None
) -> None:
    me = await user(client, "me")

    response = await client.get(
        SUGGEST_URL, headers=me[0], params={"job_id": "00000000-0000-0000-0000-000000000000"}
    )

    assert response.status_code == 404


async def test_needs_sign_in(client: AsyncClient) -> None:
    response = await client.get(
        SUGGEST_URL, params={"job_id": "00000000-0000-0000-0000-000000000000"}
    )

    assert response.status_code == 401
