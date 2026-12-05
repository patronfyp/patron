"""Tests for the CV table, versions, auto-save and its conflict check (#166,
Module 2, ADR 0030)."""

import asyncio

from httpx import AsyncClient

from app.core.rate_limit import RateLimiter
from tests.connections.helpers import count_queries, user

URL = "/api/v1/cvs"
BLANK = {"name": "Backend CV"}


async def _create(client: AsyncClient, headers: dict, name: str = "Backend CV") -> dict:
    response = await client.post(URL, headers=headers, json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


async def _save(client: AsyncClient, headers: dict, cv: dict, data: dict | None = None):
    return await client.put(
        f"{URL}/{cv['id']}",
        headers=headers,
        json={"version": cv["version"], "data": data if data is not None else cv["data"]},
    )


async def test_a_new_cv_is_blank_and_the_first_one_is_the_default(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")

    first = await _create(client, ali, "First")
    second = await _create(client, ali, "Second")

    assert first["is_default"] is True
    assert second["is_default"] is False
    assert first["version"] == 1
    assert first["template"] == "classic"
    assert first["data"]["summary"] == ""
    assert first["data"]["layout"]["order"][0] == "summary"


async def test_the_list_has_no_content_and_shows_the_latest_edit_first(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    older = await _create(client, ali, "Older")
    newer = await _create(client, ali, "Newer")
    await _save(client, ali, older, {**older["data"], "summary": "Edited last"})

    listing = (await client.get(URL, headers=ali)).json()

    assert [item["name"] for item in listing["items"]] == ["Older", "Newer"]
    assert all("data" not in item for item in listing["items"])
    assert newer["id"] in {item["id"] for item in listing["items"]}


async def test_a_user_keeps_at_most_five_cvs_even_when_creating_at_once(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    for number in range(4):
        await _create(client, ali, f"CV {number}")

    # Two creates at the same moment with room for one.
    results = await asyncio.gather(
        client.post(URL, headers=ali, json={"name": "Race A"}),
        client.post(URL, headers=ali, json={"name": "Race B"}),
    )
    sixth = await client.post(URL, headers=ali, json={"name": "Sixth"})

    assert sorted(r.status_code for r in results) == [201, 422]
    assert sixth.status_code == 422
    assert "5 CVs" in sixth.json()["detail"]
    assert len((await client.get(URL, headers=ali)).json()["items"]) == 5


async def test_saving_raises_the_version_and_keeps_the_content(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _create(client, ali)
    data = {**cv["data"], "summary": "Backend developer", "skills": ["Python", "FastAPI"]}

    saved = await _save(client, ali, cv, data)
    again = await _save(client, ali, saved.json(), {**data, "summary": "Edited"})
    read = (await client.get(f"{URL}/{cv['id']}", headers=ali)).json()

    assert saved.status_code == 200
    assert saved.json()["version"] == 2
    assert again.json()["version"] == 3
    assert read["data"]["summary"] == "Edited"
    assert read["data"]["skills"] == ["Python", "FastAPI"]


async def test_a_stale_version_gets_a_409_with_the_saved_copy_and_changes_nothing(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _create(client, ali)
    await _save(client, ali, cv, {**cv["data"], "summary": "Tab one"})

    # Tab two still holds version 1.
    stale = await _save(client, ali, cv, {**cv["data"], "summary": "Tab two"})
    read = (await client.get(f"{URL}/{cv['id']}", headers=ali)).json()

    assert stale.status_code == 409
    assert stale.json()["code"] == "cv_version_conflict"
    assert stale.json()["current"]["data"]["summary"] == "Tab one"
    assert stale.json()["current"]["version"] == 2
    assert read["data"]["summary"] == "Tab one"
    assert read["version"] == 2


async def test_two_saves_from_the_same_version_at_once_give_one_winner(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _create(client, ali)

    results = await asyncio.gather(
        _save(client, ali, cv, {**cv["data"], "summary": "A"}),
        _save(client, ali, cv, {**cv["data"], "summary": "B"}),
    )

    assert sorted(r.status_code for r in results) == [200, 409]
    assert (await client.get(f"{URL}/{cv['id']}", headers=ali)).json()["version"] == 2


async def test_content_that_breaks_the_shape_is_refused_and_nothing_is_saved(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _create(client, ali)
    base = cv["data"]
    entry = {"title": "Engineer", "organisation": "Garner"}
    bad = {
        "an unknown field, such as a forged verified mark": {
            **base,
            "education": [{**entry, "verified": True}],
        },
        "an unknown section": {**base, "hobbies": ["chess"]},
        "too many bullets": {**base, "experience": [{**entry, "bullets": ["x"] * 13}]},
        "a bullet that is too long": {**base, "experience": [{**entry, "bullets": ["x" * 301]}]},
        "too many entries": {**base, "experience": [entry] * 21},
        "too many skills": {**base, "skills": [f"s{n}" for n in range(51)]},
        "a date that is not a date": {**base, "experience": [{**entry, "start": "March 2024"}]},
        "a month that does not exist": {**base, "experience": [{**entry, "start": "2024-13"}]},
        "a section listed twice": {**base, "layout": {"order": ["summary", "summary"]}},
        "a summary that is too long": {**base, "summary": "x" * 1001},
    }

    for reason, data in bad.items():
        response = await _save(client, ali, cv, data)
        assert response.status_code == 422, reason

    assert (await client.get(f"{URL}/{cv['id']}", headers=ali)).json()["version"] == 1


async def test_a_cv_over_100_kb_is_refused(client: AsyncClient, clean_users_table: None) -> None:
    ali, _ = await user(client, "ali")
    cv = await _create(client, ali)
    # Within every single cap, but together far too long.
    entry = {"title": "T" * 120, "organisation": "O" * 120, "bullets": ["b" * 300] * 12}
    data = {
        **cv["data"],
        "experience": [entry] * 20,
        "education": [entry] * 20,
        "projects": [entry] * 20,
        "certifications": [entry] * 20,
    }

    response = await _save(client, ali, cv, data)

    assert response.status_code == 422
    assert "too long" in response.text


async def test_text_is_trimmed_and_a_blank_name_is_refused(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")

    created = await client.post(URL, headers=ali, json={"name": "  Backend CV  "})
    blank = await client.post(URL, headers=ali, json={"name": "   "})
    unknown_template = await client.post(URL, headers=ali, json={"name": "X", "template": "neon"})

    assert created.json()["name"] == "Backend CV"
    assert blank.status_code == 422
    assert unknown_template.status_code == 422


async def test_rename_template_and_default_do_not_change_the_content_version(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    first = await _create(client, ali, "First")
    second = await _create(client, ali, "Second")

    renamed = await client.patch(
        f"{URL}/{second['id']}", headers=ali, json={"name": "Data CV", "template": "compact"}
    )
    made_default = await client.patch(
        f"{URL}/{second['id']}", headers=ali, json={"is_default": True}
    )
    listing = {i["name"]: i for i in (await client.get(URL, headers=ali)).json()["items"]}

    assert renamed.json()["name"] == "Data CV"
    assert renamed.json()["template"] == "compact"
    assert renamed.json()["version"] == 1
    assert made_default.json()["is_default"] is True
    assert listing["Data CV"]["is_default"] is True
    assert listing["First"]["is_default"] is False
    assert first["id"] in {i["id"] for i in listing.values()}


async def test_a_default_cannot_be_unset_and_an_empty_change_is_refused(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _create(client, ali)

    unset = await client.patch(f"{URL}/{cv['id']}", headers=ali, json={"is_default": False})
    empty = await client.patch(f"{URL}/{cv['id']}", headers=ali, json={})
    template = await client.patch(f"{URL}/{cv['id']}", headers=ali, json={"template": "neon"})

    assert unset.status_code == 422
    assert empty.status_code == 422
    assert template.status_code == 422


async def test_a_copy_has_the_same_content_a_new_name_and_is_not_the_default(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _create(client, ali)
    saved = (await _save(client, ali, cv, {**cv["data"], "summary": "Hello"})).json()

    copy = await client.post(f"{URL}/{cv['id']}/duplicate", headers=ali)

    assert copy.status_code == 201
    assert copy.json()["name"] == "Backend CV (copy)"
    assert copy.json()["data"]["summary"] == "Hello"
    assert copy.json()["is_default"] is False
    assert copy.json()["version"] == 1
    assert copy.json()["id"] != saved["id"]


async def test_a_copy_counts_towards_the_five_and_a_long_name_still_fits(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    long_name = await _create(client, ali, "N" * 60)
    copy = await client.post(f"{URL}/{long_name['id']}/duplicate", headers=ali)
    for number in range(3):
        await _create(client, ali, f"CV {number}")

    sixth = await client.post(f"{URL}/{long_name['id']}/duplicate", headers=ali)

    assert copy.status_code == 201
    assert len(copy.json()["name"]) <= 60
    assert sixth.status_code == 422


async def test_deleting_the_default_hands_it_to_the_latest_other_cv(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    default = await _create(client, ali, "Default")
    older = await _create(client, ali, "Older")
    newer = await _create(client, ali, "Newer")
    await _save(client, ali, newer, {**newer["data"], "summary": "Edited"})

    deleted = await client.delete(f"{URL}/{default['id']}", headers=ali)
    listing = {i["name"]: i for i in (await client.get(URL, headers=ali)).json()["items"]}
    gone = await client.get(f"{URL}/{default['id']}", headers=ali)

    assert deleted.status_code == 204
    assert gone.status_code == 404
    assert set(listing) == {"Older", "Newer"}
    assert listing["Newer"]["is_default"] is True
    assert listing["Older"]["is_default"] is False
    assert older["id"] == listing["Older"]["id"]


async def test_deleting_the_last_cv_leaves_none(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _create(client, ali)

    await client.delete(f"{URL}/{cv['id']}", headers=ali)

    assert (await client.get(URL, headers=ali)).json() == {"items": []}


async def test_nobody_else_can_read_change_copy_or_delete_my_cv(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    sara, _ = await user(client, "sara")
    cv = await _create(client, ali)
    url = f"{URL}/{cv['id']}"

    read = await client.get(url, headers=sara)
    save = await _save(client, sara, cv, {**cv["data"], "summary": "Hijack"})
    patch = await client.patch(url, headers=sara, json={"name": "Hijack"})
    copy = await client.post(f"{url}/duplicate", headers=sara)
    delete = await client.delete(url, headers=sara)
    unknown = await client.get(f"{URL}/00000000-0000-0000-0000-000000000000", headers=ali)
    mine = (await client.get(url, headers=ali)).json()

    assert [r.status_code for r in (read, save, patch, copy, delete, unknown)] == [404] * 6
    assert (await client.get(URL, headers=sara)).json() == {"items": []}
    assert mine["name"] == "Backend CV"
    assert mine["data"]["summary"] == ""
    assert mine["version"] == 1


async def test_every_route_needs_a_signed_in_user(
    client: AsyncClient, clean_users_table: None
) -> None:
    some_id = "00000000-0000-0000-0000-000000000000"

    responses = [
        await client.get(URL),
        await client.post(URL, json=BLANK),
        await client.get(f"{URL}/{some_id}"),
        await client.put(f"{URL}/{some_id}", json={"version": 1, "data": {}}),
        await client.patch(f"{URL}/{some_id}", json={"name": "X"}),
        await client.post(f"{URL}/{some_id}/duplicate"),
        await client.delete(f"{URL}/{some_id}"),
    ]

    assert [r.status_code for r in responses] == [401] * 7


async def test_saving_too_often_is_refused_but_reading_is_not(
    client: AsyncClient, clean_users_table: None, limiter: RateLimiter
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _create(client, ali)

    statuses = []
    for _ in range(121):
        # A stale version still counts: it is the saving that is limited.
        statuses.append((await _save(client, ali, cv)).status_code)
    read = await client.get(f"{URL}/{cv['id']}", headers=ali)

    assert statuses[0] == 200
    assert statuses[-1] == 429
    assert read.status_code == 200


async def test_the_list_runs_the_same_queries_whatever_the_number_of_cvs(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    await _create(client, ali, "One")
    one = await count_queries(client, URL, ali)
    for number in range(4):
        await _create(client, ali, f"More {number}")

    five = await count_queries(client, URL, ali)

    assert five == one


async def test_deleting_the_user_deletes_their_cvs(
    client: AsyncClient, clean_users_table: None
) -> None:
    from sqlalchemy import text

    from app.core.database import engine

    ali, _ = await user(client, "ali")
    await _create(client, ali)

    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE TABLE users CASCADE"))
    async with engine.connect() as conn:
        remaining = (await conn.execute(text("SELECT count(*) FROM cvs"))).scalar_one()

    assert remaining == 0
