"""What a profile shows about a person (#260 to #263)."""

import uuid

from httpx import AsyncClient

from tests.connections.helpers import connect, user, verify
from tests.endorsements.helpers import GOOD_TEXT, URL, recommend, setup
from tests.fakes import RecordingSender

ABOUT = f"{URL}/about"
PROFILE = "/api/v1/profile/me"


async def _about(client: AsyncClient, viewer: tuple[dict, str], who: str) -> dict:
    response = await client.get(f"{ABOUT}/{who}", headers=viewer[0])
    assert response.status_code == 200, response.text
    return response.json()


async def _received(client: AsyncClient, sender: RecordingSender):
    """Sara has recommended Ali, and Ali has agreed to it."""
    _, job_id, ali, sara = await setup(client, sender)
    offered = await recommend(client, sara, ali, job_id)
    item = offered.json()["id"]
    await client.post(f"{URL}/{item}/accept", headers=ali[0])
    return ali, sara, item


def _switch(client: AsyncClient, person: tuple[dict, str], item: str, show: bool):
    return client.put(f"{URL}/{item}/profile", headers=person[0], json={"show": show})


async def test_it_needs_a_token(client: AsyncClient) -> None:
    assert (await client.get(f"{ABOUT}/{uuid.uuid4()}")).status_code == 401


async def test_a_recommendation_is_counted_but_hidden_until_its_subject_shows_it(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    ali, sara, item = await _received(client, sender)

    seen = await _about(client, sara, ali[1])
    assert (seen["recommendations"], seen["connections"], seen["shown"]) == (1, 1, [])
    # Ali sees it on their own profile, switched off.
    own = await _about(client, ali, ali[1])
    assert [(r["id"], r["shown"]) for r in own["shown"]] == [(item, False)]

    assert (await _switch(client, ali, item, True)).status_code == 204

    [shown] = (await _about(client, sara, ali[1]))["shown"]
    assert shown["recommendation"] == GOOD_TEXT
    assert shown["recommender"]["full_name"] == "Sara"
    assert shown["job_title"] == "Backend Engineer"

    await _switch(client, ali, item, False)
    assert (await _about(client, sara, ali[1]))["shown"] == []


async def test_only_its_subject_can_show_it(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    ali, sara, item = await _received(client, sender)

    assert (await _switch(client, sara, item, True)).status_code in (403, 404)
    assert (await _about(client, sara, ali[1]))["shown"] == []


async def test_a_withdrawn_recommendation_leaves_the_profile(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    ali, sara, item = await _received(client, sender)
    await _switch(client, ali, item, True)

    await client.post(f"{URL}/{item}/withdraw", headers=sara[0])

    seen = await _about(client, sara, ali[1])
    assert (seen["recommendations"], seen["shown"]) == (0, [])


async def test_open_to_and_what_we_have_in_common(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, sara = await user(client, "ali"), await user(client, "sara")
    await connect(client, ali, sara)
    await client.patch(
        PROFILE,
        headers=ali[0],
        json={"desired_roles": ["backend_engineer"], "work_mode": "hybrid", "salary_min": 90000},
    )

    seen = await _about(client, sara, ali[1])
    assert seen["open_to"]["desired_roles"] == ["backend_engineer"]
    assert "salary" not in str(seen)
    assert seen["in_common"] == []

    await verify(ali[1], "university", "ali@lums.edu.pk")
    await verify(sara[1], "university", "sara@lums.edu.pk")
    assert (await _about(client, sara, ali[1]))["in_common"] == ["university"]
    assert (await _about(client, ali, ali[1]))["in_common"] == []


async def test_your_current_employer_never_sees_that_you_are_looking(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, boss, friend = [await user(client, name) for name in ("ali", "boss", "friend")]
    await client.patch(PROFILE, headers=ali[0], json={"work_mode": "remote"})
    await verify(ali[1], "employer", "ali@garner.com")
    await verify(boss[1], "employer", "boss@garner.com")

    assert (await _about(client, boss, ali[1]))["open_to"] is None
    assert (await _about(client, friend, ali[1]))["open_to"] is not None

    await client.patch(PROFILE, headers=ali[0], json={"open_to_referrers": False})
    assert (await _about(client, friend, ali[1]))["open_to"] is None


async def test_no_such_person_is_404(client: AsyncClient, clean_users_table: None) -> None:
    ali = await user(client, "ali")

    assert (await client.get(f"{ABOUT}/{uuid.uuid4()}", headers=ali[0])).status_code == 404
