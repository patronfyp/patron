"""Tests for what a company sees: the recommendations submitted for its jobs
(#147, Module 5C.1, ADR 0028)."""

from httpx import AsyncClient

from tests.companies.helpers import COMPANY_URL, join_garner, verified_recruiter
from tests.connections.helpers import connect, count_queries, user, verify
from tests.endorsements.helpers import (
    GOOD_TEXT,
    JOBS_URL,
    URL,
    Person,
    ask,
    expire,
    open_job,
    recommend,
    setup,
)
from tests.fakes import RecordingSender

SECRET_NOTE = "My private note to the person I asked"


def _recommendations_url(job_id: str) -> str:
    return f"{JOBS_URL}/{job_id}/recommendations"


async def _friend(client: AsyncClient, ali: Person, name: str) -> Person:
    """Someone Ali is connected to."""
    friend = await user(client, name)
    await connect(client, ali, friend)
    return friend


async def _submitted(client: AsyncClient, ali: Person, friend: Person, job_id: str) -> str:
    """Ali asks `friend`, who submits a recommendation. Returns its id."""
    request = (await ask(client, ali, friend, job_id, note=SECRET_NOTE)).json()["id"]
    await client.post(
        f"{URL}/{request}/submit", headers=friend[0], json={"recommendation": GOOD_TEXT}
    )
    return request


async def test_the_company_sees_who_recommended_whom_and_what_they_wrote(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    request_id = await _submitted(client, ali, sara, job_id)

    response = await client.get(_recommendations_url(job_id), headers=owner)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["id"] == request_id
    assert item["recommender"]["full_name"] == "Sara"
    assert item["candidate"]["full_name"] == "Ali"
    assert item["relationship"] == "professional"
    assert item["recommendation"] == GOOD_TEXT
    assert item["submitted_at"]
    # Only these fields: never the note, a decline reason, or the endorsement's state.
    assert set(item) == {
        "id",
        "recommender",
        "candidate",
        "relationship",
        "recommendation",
        "submitted_at",
        "type",
        "reference_code",
        "bonus_eligible",
        "company_status",
    }
    assert SECRET_NOTE not in response.text


async def test_only_submitted_recommendations_are_ever_shown(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    bilal, carol, dan, eve, fay, gus = [
        await _friend(client, ali, name) for name in ("bilal", "carol", "dan", "eve", "fay", "gus")
    ]
    # Shown: Sara's, answered after Ali asked; and Bilal's, accepted by Ali.
    await _submitted(client, ali, sara, job_id)
    offered = (await recommend(client, bilal, ali, job_id)).json()["id"]
    await client.post(f"{URL}/{offered}/accept", headers=ali[0])
    # Never shown: still waiting, waiting for consent, declined, withdrawn, expired.
    await ask(client, ali, carol, job_id)
    await recommend(client, dan, ali, job_id)
    declined = (await ask(client, ali, eve, job_id)).json()["id"]
    await client.post(f"{URL}/{declined}/decline", headers=eve[0], json={"reason": "Not sure"})
    withdrawn = await _submitted(client, ali, fay, job_id)
    await client.post(f"{URL}/{withdrawn}/withdraw", headers=ali[0])
    lapsed = (await ask(client, ali, gus, job_id)).json()["id"]
    await expire(lapsed)

    page = (await client.get(_recommendations_url(job_id), headers=owner)).json()
    jobs = (await client.get(JOBS_URL, headers=owner)).json()["items"]

    assert page["total"] == 2
    assert {item["recommender"]["full_name"] for item in page["items"]} == {"Sara", "Bilal"}
    assert "Not sure" not in str(page)
    # The same two, as the count in the company's job list.
    assert [job["recommendation_count"] for job in jobs] == [2]


async def test_the_relationship_comes_from_verified_emails(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    bilal, carol = await _friend(client, ali, "bilal"), await _friend(client, ali, "carol")
    # Sara shares Ali's university; Bilal shares it and an employer; Carol neither.
    for person in (ali, sara, bilal):
        await verify(person[1], "university", f"{person[1][:6]}@lums.edu.pk")
    for person in (ali, bilal):
        await verify(person[1], "employer", f"{person[1][:6]}@garner.com")
    for friend in (sara, bilal, carol):
        await _submitted(client, ali, friend, job_id)

    page = (await client.get(_recommendations_url(job_id), headers=owner)).json()

    by_name = {item["recommender"]["full_name"]: item["relationship"] for item in page["items"]}
    assert by_name == {"Sara": "alumni", "Bilal": "both", "Carol": "professional"}


async def test_any_member_of_the_company_can_read_them_and_nobody_else(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    await _submitted(client, ali, sara, job_id)
    interviewer = await join_garner(client, owner, sender, "zara@garner.com", "interviewer")
    other_owner = await verified_recruiter(client, sender, "omar@acme.io")
    await client.post(
        COMPANY_URL,
        headers=other_owner,
        json={
            "name": "Acme Robotics",
            "website": "acme.io",
            "size": "51-200",
            "industry": "software",
            "headquarters": "Karachi",
        },
    )
    no_company = await verified_recruiter(client, sender, "lena@nowhere.io")

    seen_by_owner = await client.get(_recommendations_url(job_id), headers=owner)
    seen_by_interviewer = await client.get(_recommendations_url(job_id), headers=interviewer)
    other_company = await client.get(_recommendations_url(job_id), headers=other_owner)
    candidate = await client.get(_recommendations_url(job_id), headers=ali[0])
    nobody = await client.get(_recommendations_url(job_id), headers=no_company)
    unknown = await client.get(
        _recommendations_url("00000000-0000-0000-0000-000000000000"), headers=owner
    )
    signed_out = await client.get(_recommendations_url(job_id))

    assert seen_by_owner.status_code == 200
    assert seen_by_interviewer.status_code == 200  # interviewers read; they never edit
    assert seen_by_interviewer.json()["total"] == 1
    assert other_company.status_code == 404
    assert candidate.status_code == 404
    assert nobody.status_code == 404
    assert unknown.status_code == 404
    assert signed_out.status_code == 401


async def test_a_closed_job_still_shows_its_recommendations(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    await _submitted(client, ali, sara, job_id)
    await client.post(f"{JOBS_URL}/{job_id}/close", headers=owner, json={})

    page = await client.get(_recommendations_url(job_id), headers=owner)

    assert page.status_code == 200
    assert page.json()["total"] == 1


async def test_the_list_is_newest_first_and_paged(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    friends = [sara] + [await _friend(client, ali, name) for name in ("bilal", "carol")]
    submitted = [await _submitted(client, ali, friend, job_id) for friend in friends]

    first = (
        await client.get(_recommendations_url(job_id), headers=owner, params={"limit": 2})
    ).json()
    rest = (
        await client.get(
            _recommendations_url(job_id), headers=owner, params={"limit": 2, "offset": 2}
        )
    ).json()
    too_big = await client.get(_recommendations_url(job_id), headers=owner, params={"limit": 51})

    assert first["total"] == 3
    assert [item["id"] for item in first["items"] + rest["items"]] == submitted[::-1]
    assert too_big.status_code == 422


async def test_the_count_is_on_each_job_and_one_job_does_not_see_anothers(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    empty_job = await open_job(client, owner, "Data Engineer")
    await _submitted(client, ali, sara, job_id)

    jobs = (await client.get(JOBS_URL, headers=owner)).json()["items"]
    one = (await client.get(f"{JOBS_URL}/{job_id}", headers=owner)).json()
    none = await client.get(_recommendations_url(empty_job), headers=owner)

    assert {job["id"]: job["recommendation_count"] for job in jobs} == {job_id: 1, empty_job: 0}
    assert one["recommendation_count"] == 1
    assert none.json() == {"items": [], "total": 0}


async def test_the_company_pages_run_the_same_queries_whatever_their_size(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    await _submitted(client, ali, sara, job_id)
    one_rec = await count_queries(client, _recommendations_url(job_id), owner)
    one_job = await count_queries(client, JOBS_URL, owner)
    for name in ("bilal", "carol", "dan"):
        await _submitted(client, ali, await _friend(client, ali, name), job_id)
    for number in range(3):
        await open_job(client, owner, f"Job {number}")

    four_recs = await count_queries(client, _recommendations_url(job_id), owner)
    four_jobs = await count_queries(client, JOBS_URL, owner)

    assert four_recs == one_rec
    assert four_jobs == one_job
