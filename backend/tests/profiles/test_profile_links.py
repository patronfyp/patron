"""GitHub and portfolio links on a profile: stored in one form, public, and
never anything but a web address."""

import pytest
from httpx import AsyncClient

from tests.connections.helpers import PROFILE_URL, user

pytestmark = pytest.mark.usefixtures("clean_users_table")


async def test_links_are_stored_in_one_form_and_shown_to_others(client: AsyncClient) -> None:
    ali = await user(client, "ali")
    sara = await user(client, "sara")

    saved = await client.patch(
        f"{PROFILE_URL}/me",
        headers=ali[0],
        json={"github_url": "www.github.com/ali-hassan/", "portfolio_url": "alihassan.dev/work"},
    )

    assert saved.status_code == 200
    seen = (await client.get(f"{PROFILE_URL}/{ali[1]}", headers=sara[0])).json()
    assert seen["github_url"] == "https://github.com/ali-hassan"
    assert seen["portfolio_url"] == "https://alihassan.dev/work"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("github_url", "gitlab.com/ali"),
        ("github_url", "github.com/ali/some-repo"),
        ("portfolio_url", "javascript:alert(1)"),
        ("portfolio_url", "not a link"),
        ("portfolio_url", "ftp://files.example.com"),
    ],
)
async def test_refuses_what_is_not_that_kind_of_link(
    client: AsyncClient, field: str, value: str
) -> None:
    ali = await user(client, "ali")

    response = await client.patch(f"{PROFILE_URL}/me", headers=ali[0], json={field: value})

    assert response.status_code == 422


async def test_an_emptied_link_is_cleared(client: AsyncClient) -> None:
    ali = await user(client, "ali")
    await client.patch(f"{PROFILE_URL}/me", headers=ali[0], json={"github_url": "github.com/ali"})

    response = await client.patch(f"{PROFILE_URL}/me", headers=ali[0], json={"github_url": ""})

    assert response.json()["github_url"] is None
