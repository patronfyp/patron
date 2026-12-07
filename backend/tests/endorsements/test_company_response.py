"""The company's answer to a recommendation or referral (ADR 0032, decision 8):
who may give it, who is told, and that it closes the door on withdrawing."""

import pytest
from httpx import AsyncClient

from app.core.rate_limit import COMPANY_ANSWERS_PER_USER, RateLimiter
from tests.companies.helpers import COMPANY_URL, GARNER, join_garner, verified_recruiter
from tests.connections.helpers import verify
from tests.endorsements.helpers import (
    GOOD_TEXT,
    JOBS_URL,
    NOTIFICATIONS_URL,
    URL,
    Person,
    ask,
    open_job,
    recommend,
    setup,
)
from tests.fakes import RecordingSender

REFERRALS_URL = "/api/v1/referrals"

pytestmark = pytest.mark.usefixtures("clean_users_table")


async def submitted(
    client: AsyncClient, url: str, endorser: Person, candidate: Person, job_id: str
) -> str:
    """Offered by `endorser` and accepted: it is now with the company."""
    body = {"job_id": job_id, "candidate_id": candidate[1], "recommendation": GOOD_TEXT}
    offered = (await client.post(url, headers=endorser[0], json=body)).json()
    await client.post(f"{url}/{offered['id']}/accept", headers=candidate[0])
    return offered["id"]


async def answer(client: AsyncClient, headers: dict, job_id: str, item_id: str, status: str):
    url = f"{JOBS_URL}/{job_id}/recommendations/{item_id}/response"
    return await client.put(url, headers=headers, json={"status": status})


async def notices(client: AsyncClient, person: Person) -> list[dict]:
    items = (await client.get(NOTIFICATIONS_URL, headers=person[0])).json()["items"]
    return [item for item in items if item["type"].endswith("_answered")]


async def test_the_company_lists_both_kinds_and_answers(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    await verify(sara[1], "employer", "sara@garner.com")
    recommendation = await submitted(client, URL, sara, ali, job_id)
    referral = await submitted(client, REFERRALS_URL, sara, ali, job_id)

    listed = (await client.get(f"{JOBS_URL}/{job_id}/recommendations", headers=owner)).json()
    assert listed["total"] == 2
    by_id = {item["id"]: item for item in listed["items"]}
    assert by_id[recommendation]["type"] == "recommendation"
    assert by_id[recommendation]["reference_code"] is None
    assert by_id[referral]["type"] == "employee_referral"
    assert by_id[referral]["reference_code"].startswith("REF-")
    assert by_id[referral]["company_status"] is None
    job = (await client.get(f"{JOBS_URL}/{job_id}", headers=owner)).json()
    assert job["recommendation_count"] == 2

    done = await answer(client, owner, job_id, referral, "shortlisted")
    assert done.status_code == 200
    assert done.json()["company_status"] == "shortlisted"

    for person, title in (
        (ali, "Garner shortlisted your referral"),
        (sara, "Garner shortlisted your referral for Ali"),
    ):
        (notice,) = await notices(client, person)
        assert notice["title"] == title
        assert notice["link"] == f"/referrals/{referral}"
        seen = (await client.get(f"{REFERRALS_URL}/{referral}", headers=person[0])).json()
        assert seen["company_status"] == "shortlisted"


async def test_an_answer_can_be_corrected_and_says_nothing_if_unchanged(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    item = await submitted(client, URL, sara, ali, job_id)

    await answer(client, owner, job_id, item, "rejected")
    await answer(client, owner, job_id, item, "rejected")
    assert [n["title"] for n in await notices(client, ali)] == [
        "Garner didn't take forward your recommendation"
    ]
    corrected = await answer(client, owner, job_id, item, "reviewed")
    assert corrected.json()["company_status"] == "reviewed"
    assert len(await notices(client, ali)) == 2
    assert (await answer(client, owner, job_id, item, "hired")).status_code == 422


async def test_neither_side_can_withdraw_after_an_answer(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    item = await submitted(client, URL, sara, ali, job_id)
    await answer(client, owner, job_id, item, "reviewed")

    for person in (ali, sara):
        response = await client.post(f"{URL}/{item}/withdraw", headers=person[0])
        assert response.status_code == 409
        assert "already answered" in response.json()["detail"]


async def test_only_the_jobs_own_company_may_answer(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    item = await submitted(client, URL, sara, ali, job_id)
    interviewer = await join_garner(client, owner, sender, "imran@garner.com", "interviewer")
    outsider = await verified_recruiter(client, sender, "zara@elsewhere.com")
    other = {**GARNER, "name": "Elsewhere", "website": "https://elsewhere.com"}
    await client.post(COMPANY_URL, headers=outsider, json=other)

    assert (await answer(client, interviewer, job_id, item, "reviewed")).status_code == 403
    listed = await client.get(f"{JOBS_URL}/{job_id}/recommendations", headers=interviewer)
    assert listed.status_code == 200
    assert (await answer(client, outsider, job_id, item, "reviewed")).status_code == 404
    assert (await answer(client, ali[0], job_id, item, "reviewed")).status_code == 404

    # Another job of the same company is not a way in either.
    second = await open_job(client, owner, "Data Engineer")
    assert (await answer(client, owner, second, item, "reviewed")).status_code == 404


async def test_only_what_was_submitted_can_be_answered(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    waiting = (await ask(client, ali, sara, job_id)).json()["id"]
    assert (await answer(client, owner, job_id, waiting, "reviewed")).status_code == 404

    await client.post(f"{URL}/{waiting}/withdraw", headers=ali[0])
    offered = (await recommend(client, ali, sara, job_id)).json()["id"]
    assert (await answer(client, owner, job_id, offered, "reviewed")).status_code == 404


async def test_answers_are_rate_limited(
    client: AsyncClient, sender: RecordingSender, limiter: RateLimiter
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    item = await submitted(client, URL, sara, ali, job_id)
    me = (await client.get("/api/v1/auth/me", headers=owner)).json()["id"]
    for _ in range(COMPANY_ANSWERS_PER_USER.max_attempts):
        await limiter.hit(COMPANY_ANSWERS_PER_USER, me)

    assert (await answer(client, owner, job_id, item, "reviewed")).status_code == 429
