"""The CV sections on a profile: private until their owner turns them on, and
never the CV's contact details."""

import pytest
from httpx import AsyncClient

from tests.connections.helpers import PROFILE_URL, user

pytestmark = pytest.mark.usefixtures("clean_users_table")

CVS_URL = "/api/v1/cvs"


async def _with_cv(client: AsyncClient):
    """Ali with a default CV, and Sara who looks at Ali's profile."""
    ali = await user(client, "ali")
    sara = await user(client, "sara")
    created = (await client.post(CVS_URL, headers=ali[0], json={"name": "Main CV"})).json()
    data = created["data"]
    data["basics"]["phone"] = "+923001234567"
    data["projects"] = [{"title": "Booking API", "organisation": "Python, FastAPI"}]
    data["languages"] = [{"name": "Urdu", "level": "Native"}]
    saved = await client.put(
        f"{CVS_URL}/{created['id']}",
        headers=ali[0],
        json={"data": data, "version": created["version"]},
    )
    assert saved.status_code == 200, saved.text
    return ali, sara


async def test_the_owner_sees_them_and_others_do_not_until_turned_on(
    client: AsyncClient,
) -> None:
    ali, sara = await _with_cv(client)
    url = f"/api/v1/profile/{ali[1]}/portfolio"

    own = (await client.get(url, headers=ali[0])).json()
    assert [p["title"] for p in own["projects"]] == ["Booking API"]
    assert (await client.get(url, headers=sara[0])).json()["projects"] == []

    await client.patch(PROFILE_URL, headers=ali[0], json={"show_cv_sections": True})

    seen = await client.get(url, headers=sara[0])
    assert seen.json()["projects"][0]["title"] == "Booking API"
    assert seen.json()["languages"] == [{"name": "Urdu", "level": "Native"}]
    assert "+923001234567" not in seen.text


async def test_without_a_cv_every_section_is_empty(client: AsyncClient) -> None:
    ali = await user(client, "ali")

    response = await client.get(f"/api/v1/profile/{ali[1]}/portfolio", headers=ali[0])

    assert response.status_code == 200
    assert all(section == [] for section in response.json().values())


async def test_needs_sign_in(client: AsyncClient) -> None:
    response = await client.get("/api/v1/profile/00000000-0000-0000-0000-000000000000/portfolio")

    assert response.status_code == 401
