"""Tests for showing recommendations on a CV (#168, ADR 0030 decision 7)."""

from httpx import AsyncClient

from tests.connections.helpers import connect, count_queries, user, verify
from tests.endorsements.helpers import GOOD_TEXT, URL, Person, ask, recommend, setup
from tests.fakes import RecordingSender

CVS = "/api/v1/cvs"


async def _submitted(client: AsyncClient, candidate: Person, endorser: Person, job_id: str) -> str:
    """`candidate` asks `endorser`, who submits. Returns the recommendation id."""
    rec_id = (await ask(client, candidate, endorser, job_id)).json()["id"]
    response = await client.post(
        f"{URL}/{rec_id}/submit", headers=endorser[0], json={"recommendation": GOOD_TEXT}
    )
    assert response.status_code == 200, response.text
    return rec_id


async def _cv(client: AsyncClient, person: Person) -> dict:
    return (await client.post(CVS, headers=person[0], json={"name": "My CV"})).json()


async def _show(client: AsyncClient, person: Person, cv: dict, ids: list[str]):
    return await client.put(
        f"{CVS}/{cv['id']}",
        headers=person[0],
        json={"version": cv["version"], "data": {**cv["data"], "recommendations": ids}},
    )


async def test_a_submitted_recommendation_shows_on_the_cv(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    rec_id = await _submitted(client, ali, sara, job_id)
    cv = await _cv(client, ali)

    saved = await _show(client, ali, cv, [rec_id])

    assert saved.status_code == 200
    shown = saved.json()["recommendations"]
    assert len(shown) == 1
    assert shown[0]["id"] == rec_id
    assert shown[0]["recommender"]["full_name"] == "Sara"
    assert shown[0]["relationship"] == "professional"
    assert shown[0]["recommendation"] == GOOD_TEXT
    assert shown[0]["submitted_at"]
    # The CV keeps only the id; the text is loaded on every read.
    assert saved.json()["data"]["recommendations"] == [rec_id]


async def test_how_they_know_each_other_comes_from_verified_emails(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    for person in (ali, sara):
        await verify(person[1], "university", f"{person[1][:6]}@lums.edu.pk")
    rec_id = await _submitted(client, ali, sara, job_id)
    cv = await _cv(client, ali)

    shown = (await _show(client, ali, cv, [rec_id])).json()["recommendations"]

    assert shown[0]["relationship"] == "alumni"


async def test_the_chosen_order_is_kept(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    bilal = await user(client, "bilal")
    await connect(client, ali, bilal)
    first = await _submitted(client, ali, sara, job_id)
    second = await _submitted(client, ali, bilal, job_id)
    cv = await _cv(client, ali)

    shown = (await _show(client, ali, cv, [second, first])).json()["recommendations"]

    assert [item["id"] for item in shown] == [second, first]


async def test_a_withdrawn_recommendation_disappears_without_editing_the_cv(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    rec_id = await _submitted(client, ali, sara, job_id)
    cv = (await _show(client, ali, await _cv(client, ali), [rec_id])).json()

    await client.post(f"{URL}/{rec_id}/withdraw", headers=sara[0])
    read = (await client.get(f"{CVS}/{cv['id']}", headers=ali[0])).json()

    assert read["recommendations"] == []
    # Saving again with the same ids still works.
    again = await _show(client, ali, read, [rec_id])
    assert again.status_code == 200


async def test_only_submitted_recommendations_about_me_ever_show(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    bilal, carol = await user(client, "bilal"), await user(client, "carol")
    for person in (bilal, carol):
        await connect(client, ali, person)
    await connect(client, sara, carol)
    waiting = (await ask(client, ali, bilal, job_id)).json()["id"]
    awaiting_consent = (await recommend(client, carol, ali, job_id)).json()["id"]
    # Carol recommended Sara: submitted, but about someone else.
    about_sara = (await recommend(client, carol, sara, job_id)).json()["id"]
    await client.post(f"{URL}/{about_sara}/accept", headers=sara[0])
    unknown = "00000000-0000-0000-0000-000000000000"
    cv = await _cv(client, ali)

    saved = await _show(client, ali, cv, [waiting, awaiting_consent, about_sara, unknown])

    assert saved.status_code == 200
    assert saved.json()["recommendations"] == []
    assert GOOD_TEXT not in saved.text


async def test_an_accepted_offer_shows_like_an_answered_request(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    offered = (await recommend(client, sara, ali, job_id)).json()["id"]
    await client.post(f"{URL}/{offered}/accept", headers=ali[0])
    cv = await _cv(client, ali)

    shown = (await _show(client, ali, cv, [offered])).json()["recommendations"]

    assert [item["id"] for item in shown] == [offered]


async def test_at_most_five_each_once(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    rec_id = await _submitted(client, ali, sara, job_id)
    cv = await _cv(client, ali)
    some = "00000000-0000-0000-0000-00000000000"

    twice = await _show(client, ali, cv, [rec_id, rec_id])
    six = await _show(client, ali, cv, [f"{some}{n}" for n in range(6)])
    not_an_id = await _show(client, ali, cv, ["abc"])

    assert [r.status_code for r in (twice, six, not_an_id)] == [422, 422, 422]


async def test_a_cv_read_runs_the_same_queries_for_one_or_five_recommendations(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    friends = [sara]
    for name in ("bilal", "carol", "dan", "eve"):
        friend = await user(client, name)
        await connect(client, ali, friend)
        friends.append(friend)
    ids = [await _submitted(client, ali, friend, job_id) for friend in friends]
    cv = (await _show(client, ali, await _cv(client, ali), ids[:1])).json()
    url = f"{CVS}/{cv['id']}"
    one = await count_queries(client, url, ali[0])

    await _show(client, ali, cv, ids)
    five = await count_queries(client, url, ali[0])

    assert (await client.get(url, headers=ali[0])).json()["recommendations"].__len__() == 5
    assert five == one
