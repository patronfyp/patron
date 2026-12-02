"""People, jobs and steps shared by the recommendation tests."""

import uuid
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import update

from app.core.database import SessionLocal
from app.modules.endorsements.models import Endorsement
from tests.companies.helpers import garner_owner
from tests.connections.helpers import connect, user
from tests.fakes import RecordingSender

URL = "/api/v1/recommendations"
REQUESTS_URL = f"{URL}/requests"
JOBS_URL = "/api/v1/companies/me/jobs"
NOTIFICATIONS_URL = "/api/v1/notifications/me"
CV_URL = "/api/v1/profile/me/cv"

POSTING = {
    "title": "Backend Engineer",
    "location": "Lahore",
    "work_mode": "hybrid",
    "description": "Build and run the APIs behind our payments product, with a small team.",
    "job_type": "full_time",
    "level": "mid",
}
GOOD_TEXT = "Ali shipped our payments API on time and owned every incident with real care."
PDF = b"%PDF-1.7\n" + b"rest-of-document"

# (auth headers, user id)
Person = tuple[dict, str]


async def open_job(client: AsyncClient, owner: dict, title: str = "Backend Engineer") -> str:
    """A published (open) Garner job."""
    job = (await client.post(JOBS_URL, headers=owner, json={**POSTING, "title": title})).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    return job["id"]


async def setup(client: AsyncClient, sender: RecordingSender) -> tuple[dict, str, Person, Person]:
    """Garner's owner with an open job, and Ali and Sara, who are connected."""
    owner = await garner_owner(client, sender)
    job_id = await open_job(client, owner)
    ali, sara = await user(client, "ali"), await user(client, "sara")
    await connect(client, ali, sara)
    return owner, job_id, ali, sara


async def ask(client: AsyncClient, candidate: Person, endorser: Person, job_id: str, **extra):
    """`candidate` asks `endorser` for a recommendation (5A)."""
    return await client.post(
        REQUESTS_URL,
        headers=candidate[0],
        json={"job_id": job_id, "endorser_id": endorser[1], **extra},
    )


async def recommend(
    client: AsyncClient, endorser: Person, candidate: Person, job_id: str, text: str = GOOD_TEXT
):
    """`endorser` recommends `candidate`, unasked (5B)."""
    return await client.post(
        URL,
        headers=endorser[0],
        json={"job_id": job_id, "candidate_id": candidate[1], "recommendation": text},
    )


async def titles(client: AsyncClient, person: Person) -> list[str]:
    """Their recommendation notices, newest first (connecting sent others)."""
    items = (await client.get(NOTIFICATIONS_URL, headers=person[0])).json()["items"]
    return [item["title"] for item in items if item["type"].startswith("recommendation_")]


async def expire(endorsement_id: str) -> None:
    """Move a waiting endorsement's deadline into the past."""
    async with SessionLocal() as session:
        await session.execute(
            update(Endorsement)
            .where(Endorsement.id == uuid.UUID(endorsement_id))
            .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        await session.commit()
