"""The demo data script (#207). It drives the real API, so when a rule changes
these tests are what tells us the demo data no longer loads."""

import importlib.util
from collections.abc import AsyncIterator
from pathlib import Path
from types import ModuleType

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.core.database import SessionLocal, engine
from tests.fakes import MemoryStorage

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "seed_demo.py"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("seed_demo", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def seed_demo() -> ModuleType:
    return load_script()


@pytest.fixture
async def seeded(
    seed_demo: ModuleType, clean_users_table: None, storage: MemoryStorage
) -> AsyncIterator[ModuleType]:
    await seed_demo.refuse_unless_safe(True)
    seed_demo.DEMO = await seed_demo.seed()
    yield seed_demo
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE TABLE users CASCADE"))


async def scalar(query: str, **values: str) -> int:
    async with SessionLocal() as session:
        return (await session.execute(text(query), values)).scalar_one()


async def test_it_refuses_without_reset_and_deletes_nothing(
    seed_demo: ModuleType, client: AsyncClient, clean_users_table: None
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "keep@example.com",
            "password": "secret123",
            "full_name": "K",
            "role": "candidate",
        },
    )

    with pytest.raises(SystemExit, match="Refusing without --reset"):
        await seed_demo.refuse_unless_safe(False)

    assert await scalar("SELECT count(*) FROM users") == 1


async def test_it_refuses_in_production(
    seed_demo: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Production:
        app_env = "production"

    monkeypatch.setattr(seed_demo, "get_settings", lambda: Production())

    with pytest.raises(SystemExit, match="production"):
        await seed_demo.refuse_unless_safe(True)


async def test_it_loads_the_whole_demo(seeded: ModuleType, client: AsyncClient) -> None:
    demo = seeded.DEMO

    assert demo.counts == {
        "people": 19,
        "companies": 4,
        "jobs": 24,
        "connections": 20,
        "recs": 10,
        "refs": 8,
    }
    assert await scalar("SELECT count(*) FROM jobs WHERE status = 'open'") == 20
    assert await scalar("SELECT count(*) FROM jobs WHERE status = 'draft'") == 2
    assert await scalar("SELECT count(*) FROM jobs WHERE status = 'closed'") == 2
    # Every state a demo wants to show.
    for status in ("requested", "submitted", "declined", "withdrawn", "awaiting_consent"):
        assert await scalar("SELECT count(*) FROM endorsements WHERE status = :v", v=status) >= 1
    for answer in ("reviewed", "shortlisted", "rejected"):
        query = "SELECT count(*) FROM endorsements WHERE company_status = :v"
        assert await scalar(query, v=answer) >= 1
    assert await scalar("SELECT count(*) FROM endorsements WHERE reference_code LIKE 'REF-%'") >= 3


async def test_every_demo_account_can_sign_in(seeded: ModuleType, client: AsyncClient) -> None:
    for person in seeded.PEOPLE:
        response = await client.post(
            "/api/v1/auth/login", json={"email": person.email, "password": seeded.DEMO_PASSWORD}
        )
        assert response.status_code == 200, person.email


async def test_the_demo_shows_the_ranking_and_the_inbox(
    seeded: ModuleType, client: AsyncClient
) -> None:
    """What the demo script walks through must actually be there."""
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "ali.hassan@patron-demo.com", "password": seeded.DEMO_PASSWORD},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    for_you = (await client.get("/api/v1/jobs?for_you=true", headers=headers)).json()
    assert for_you["items"][0]["title"] == "Backend Engineer (Python)"
    assert for_you["items"][0]["match"] == 100

    job_id = for_you["items"][0]["id"]
    suggestions = (
        await client.get(f"/api/v1/recommendations/suggestions?job_id={job_id}", headers=headers)
    ).json()
    assert suggestions["items"][0]["person"]["full_name"] == "Ahmed Raza"
    assert suggestions["items"][0]["best_fit"] is True

    owner = await client.post(
        "/api/v1/auth/login",
        json={"email": "sana.malik@nexalabs-demo.com", "password": seeded.DEMO_PASSWORD},
    )
    inbox = await client.get(
        f"/api/v1/companies/me/jobs/{job_id}/recommendations",
        headers={"Authorization": f"Bearer {owner.json()['access_token']}"},
    )
    assert {item["company_status"] for item in inbox.json()["items"]} == {"shortlisted"}


async def test_running_it_again_with_reset_gives_the_same_demo(
    seeded: ModuleType, client: AsyncClient
) -> None:
    await seeded.refuse_unless_safe(True)
    again = await seeded.seed()

    assert again.counts["people"] == 19
    assert await scalar("SELECT count(*) FROM users") == 19
    assert await scalar("SELECT count(*) FROM companies") == 4


async def test_the_live_demo_path_works(seeded: ModuleType, client: AsyncClient) -> None:
    """The steps docs/DEMO.md does live, in order, with the people it names."""

    async def sign_in(email: str) -> dict:
        login = await client.post(
            "/api/v1/auth/login", json={"email": email, "password": seeded.DEMO_PASSWORD}
        )
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    ali = await sign_in("ali.hassan@patron-demo.com")
    daniyal = await sign_in("daniyal.khan@paybridge-demo.com")
    bilal = await sign_in("bilal.ahmed@paybridge-demo.com")
    mehwish = await sign_in("mehwish.ali@patron-demo.com")

    jobs = (await client.get("/api/v1/jobs?limit=50", headers=ali)).json()["items"]
    job = next(item for item in jobs if item["title"] == "Senior Backend Engineer")

    # Flow 1: Ali asks Daniyal, who is first on the list and tagged "best fit".
    suggestions = (
        await client.get(f"/api/v1/recommendations/suggestions?job_id={job['id']}", headers=ali)
    ).json()["items"]
    assert suggestions[0]["person"]["full_name"] == "Daniyal Khan"
    assert suggestions[0]["best_fit"] is True
    asked = await client.post(
        "/api/v1/recommendations/requests",
        headers=ali,
        json={"job_id": job["id"], "endorser_id": suggestions[0]["person"]["user_id"]},
    )
    assert asked.status_code == 201
    text = "Ali built a reporting endpoint for our support team and owned it from the first idea."
    submitted = await client.post(
        f"/api/v1/recommendations/{asked.json()['id']}/submit",
        headers=daniyal,
        json={"recommendation": text + " He writes tests before he is asked."},
    )
    assert submitted.status_code == 200

    # Flow 2: Daniyal answers the referral request that was waiting for him.
    waiting = (await client.get("/api/v1/referrals?as=endorser", headers=daniyal)).json()
    pending = next(
        item
        for item in waiting["items"]
        if item["status"] == "requested" and item["job"]["id"] == job["id"]
    )
    referral = await client.post(
        f"/api/v1/referrals/{pending['id']}/submit",
        headers=daniyal,
        json={"recommendation": text + " Please consider him for an interview."},
    )
    assert referral.status_code == 200
    assert referral.json()["reference_code"].startswith("REF-")

    # Flow 3: both are in Bilal's inbox, and he shortlists Ali's referral.
    inbox = (
        await client.get(f"/api/v1/companies/me/jobs/{job['id']}/recommendations", headers=bilal)
    ).json()["items"]
    assert {item["kind"] if "kind" in item else item["type"] for item in inbox} >= {
        "employee_referral",
        "recommendation",
    }
    mine = next(item for item in inbox if item["id"] == pending["id"])
    answered = await client.put(
        f"/api/v1/companies/me/jobs/{job['id']}/recommendations/{mine['id']}/response",
        headers=bilal,
        json={"status": "shortlisted"},
    )
    assert answered.status_code == 200

    # The other direction: Mehwish agrees to a recommendation Ahmed wrote unasked.
    received = (await client.get("/api/v1/recommendations?as=candidate", headers=mehwish)).json()
    waiting_for_her = next(
        item for item in received["items"] if item["status"] == "awaiting_consent"
    )
    agreed = await client.post(
        f"/api/v1/recommendations/{waiting_for_her['id']}/accept", headers=mehwish
    )
    assert agreed.status_code == 200
    assert agreed.json()["status"] == "submitted"


async def test_the_main_demo_profile_is_complete(seeded: ModuleType, client: AsyncClient) -> None:
    """Everything Home's readiness card counts, so the demo does not show "56% ready"."""
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "ali.hassan@patron-demo.com", "password": seeded.DEMO_PASSWORD},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    profile = (await client.get("/api/v1/profile/me", headers=headers)).json()
    status = (await client.get("/api/v1/verification/me", headers=headers)).json()

    for field in ("photo_url", "headline", "bio", "linkedin_url", "cv", "skills", "desired_roles"):
        assert profile[field], field
    assert status["email_verified"] is True
    assert status["university_email"]

    photo = await client.get(profile["photo_url"])
    assert photo.status_code == 200 and photo.content.startswith(b"\x89PNG")

    cvs = (await client.get("/api/v1/cvs", headers=headers)).json()
    cv = (await client.get(f"/api/v1/cvs/{cvs['items'][0]['id']}", headers=headers)).json()["data"]
    assert cv["basics"]["phone"] and len(cv["basics"]["links"]) == 2
    assert cv["experience"][0]["start"]
    assert cv["projects"] and cv["certifications"] and cv["languages"]


async def test_only_the_new_user_is_left_bare(seeded: ModuleType, client: AsyncClient) -> None:
    for person in seeded.PEOPLE:
        login = await client.post(
            "/api/v1/auth/login", json={"email": person.email, "password": seeded.DEMO_PASSWORD}
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        profile = (await client.get("/api/v1/profile/me", headers=headers)).json()
        me = (await client.get("/api/v1/auth/me", headers=headers)).json()

        bare = person.key == seeded.NEW_USER
        assert bool(profile["photo_url"]) is not bare, person.email
        assert me["is_email_verified"] is not bare, person.email
        if person.role == "candidate":
            assert bool(profile["cv"]) is not bare, person.email
