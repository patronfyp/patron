"""Tests for asking for, writing, declining and withdrawing recommendations
(#143, Module 5A, ADR 0028)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal
from app.core.rate_limit import RECOMMENDATION_REQUESTS_PER_USER, RateLimiter
from app.modules.endorsements.models import Endorsement
from tests.companies.helpers import garner_owner
from tests.connections.helpers import connect, count_queries, user
from tests.fakes import MemoryStorage, RecordingSender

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

Person = tuple[dict, str]


async def _job(client: AsyncClient, owner: dict, title: str = "Backend Engineer") -> str:
    """A published (open) Garner job."""
    job = (await client.post(JOBS_URL, headers=owner, json={**POSTING, "title": title})).json()
    await client.post(f"{JOBS_URL}/{job['id']}/publish", headers=owner, json={})
    return job["id"]


async def _setup(client: AsyncClient, sender: RecordingSender) -> tuple[dict, str, Person, Person]:
    """Garner's owner with an open job, and Ali and Sara, who are connected."""
    owner = await garner_owner(client, sender)
    job_id = await _job(client, owner)
    ali, sara = await user(client, "ali"), await user(client, "sara")
    await connect(client, ali, sara)
    return owner, job_id, ali, sara


async def _ask(client: AsyncClient, candidate: Person, endorser: Person, job_id: str, **extra):
    return await client.post(
        REQUESTS_URL,
        headers=candidate[0],
        json={"job_id": job_id, "endorser_id": endorser[1], **extra},
    )


async def _titles(client: AsyncClient, person: Person) -> list[str]:
    """Their recommendation notices, newest first (connecting sent others)."""
    items = (await client.get(NOTIFICATIONS_URL, headers=person[0])).json()["items"]
    return [item["title"] for item in items if item["type"].startswith("recommendation_")]


async def _expire(endorsement_id: str) -> None:
    """Move a request's deadline into the past."""
    async with SessionLocal() as session:
        await session.execute(
            update(Endorsement)
            .where(Endorsement.id == uuid.UUID(endorsement_id))
            .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        await session.commit()


# --- asking -----------------------------------------------------------------


async def test_asking_a_connection_creates_a_request_and_tells_them(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await _setup(client, sender)

    response = await _ask(client, ali, sara, job_id, note="  I built two payment APIs.  ")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "requested"
    assert body["initiated_by"] == "candidate"
    assert body["my_side"] == "candidate"
    assert body["request_note"] == "I built two payment APIs."
    assert body["candidate"]["full_name"] == "Ali"
    assert body["endorser"]["full_name"] == "Sara"
    assert body["job"]["title"] == "Backend Engineer"
    assert body["job"]["status"] == "open"
    assert body["job"]["company"]["name"] == "Garner"
    expires = datetime.fromisoformat(body["expires_at"])
    assert timedelta(days=6, hours=23) < expires - datetime.now(UTC) <= timedelta(days=7)
    # Sara sees it from her side, and was told in the app and by email.
    theirs = (await client.get(f"{URL}/{body['id']}", headers=sara[0])).json()
    assert theirs["my_side"] == "endorser"
    assert await _titles(client, sara) == ["Ali asked you for a recommendation"]
    email = sender.sent[-1]
    assert email["to"] == "sara@example.com"
    assert email["subject"] == "Ali asked you for a recommendation"
    assert "Backend Engineer at Garner" in email["body"]
    assert f"/recommendations/{body['id']}" in email["body"]
    # The candidate's note stays in the app.
    assert "payment APIs" not in email["body"]


async def test_only_a_connection_and_only_an_open_job(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await _setup(client, sender)
    stranger = await user(client, "zoe")
    draft = (await client.post(JOBS_URL, headers=owner, json=POSTING)).json()["id"]
    closed = await _job(client, owner, "Closed role")
    await client.post(f"{JOBS_URL}/{closed}/close", headers=owner, json={})

    yourself = await _ask(client, ali, ali, job_id)
    not_connected = await _ask(client, ali, stranger, job_id)
    nobody = await client.post(
        REQUESTS_URL, headers=ali[0], json={"job_id": job_id, "endorser_id": str(uuid.uuid4())}
    )
    on_draft = await _ask(client, ali, sara, draft)
    on_closed = await _ask(client, ali, sara, closed)
    no_job = await _ask(client, ali, sara, str(uuid.uuid4()))

    assert yourself.status_code == 422
    assert not_connected.status_code == 422
    assert nobody.status_code == 404
    assert on_draft.status_code == 404
    assert on_closed.status_code == 404
    assert no_job.status_code == 404


async def test_one_request_per_pair_per_job(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await _setup(client, sender)
    other_job = await _job(client, owner, "Data Engineer")

    first = await _ask(client, ali, sara, job_id)
    again = await _ask(client, ali, sara, job_id)
    another_job = await _ask(client, ali, sara, other_job)

    assert first.status_code == 201
    assert again.status_code == 409
    assert another_job.status_code == 201


# --- answering --------------------------------------------------------------


async def test_the_endorser_submits_and_the_candidate_is_told(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await _setup(client, sender)
    request_id = (await _ask(client, ali, sara, job_id)).json()["id"]

    too_short = await client.post(
        f"{URL}/{request_id}/submit", headers=sara[0], json={"recommendation": "Great guy."}
    )
    by_candidate = await client.post(
        f"{URL}/{request_id}/submit", headers=ali[0], json={"recommendation": GOOD_TEXT}
    )
    submitted = await client.post(
        f"{URL}/{request_id}/submit", headers=sara[0], json={"recommendation": GOOD_TEXT}
    )
    twice = await client.post(
        f"{URL}/{request_id}/submit", headers=sara[0], json={"recommendation": GOOD_TEXT}
    )

    assert too_short.status_code == 422
    assert by_candidate.status_code == 404
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "submitted"
    assert submitted.json()["responded_at"] is not None
    assert twice.status_code == 409
    mine = (await client.get(f"{URL}/{request_id}", headers=ali[0])).json()
    assert mine["recommendation"] == GOOD_TEXT
    assert await _titles(client, ali) == ["Sara recommended you"]


async def test_a_decline_keeps_its_reason_private_and_is_final_for_the_job(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await _setup(client, sender)
    request_id = (await _ask(client, ali, sara, job_id)).json()["id"]

    declined = await client.post(
        f"{URL}/{request_id}/decline", headers=sara[0], json={"reason": "We never worked together"}
    )

    assert declined.status_code == 200
    assert declined.json()["decline_reason"] == "We never worked together"
    seen_by_ali = (await client.get(f"{URL}/{request_id}", headers=ali[0])).json()
    assert seen_by_ali["status"] == "declined"
    assert seen_by_ali["decline_reason"] is None
    listed = (await client.get(URL, headers=ali[0], params={"as": "candidate"})).json()
    assert listed["items"][0]["decline_reason"] is None
    notices = (await client.get(NOTIFICATIONS_URL, headers=ali[0])).json()["items"]
    assert notices[0]["title"] == "Sara can't recommend you"
    assert "worked together" not in str(notices)
    # Final for this job: Ali can't ask Sara again.
    assert (await _ask(client, ali, sara, job_id)).status_code == 409
    # And an answered request can't be answered again.
    resubmit = await client.post(
        f"{URL}/{request_id}/submit", headers=sara[0], json={"recommendation": GOOD_TEXT}
    )
    assert resubmit.status_code == 409


async def test_either_side_can_withdraw_while_it_is_live(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await _setup(client, sender)
    asked = (await _ask(client, ali, sara, job_id)).json()["id"]

    by_ali = await client.post(f"{URL}/{asked}/withdraw", headers=ali[0])

    assert by_ali.status_code == 200
    assert by_ali.json()["status"] == "withdrawn"
    assert by_ali.json()["withdrawn_by_me"] is True
    seen_by_sara = (await client.get(f"{URL}/{asked}", headers=sara[0])).json()
    assert seen_by_sara["withdrawn_by_me"] is False
    assert await _titles(client, sara) == [
        "Ali withdrew a recommendation",
        "Ali asked you for a recommendation",
    ]
    assert (await client.post(f"{URL}/{asked}/withdraw", headers=ali[0])).status_code == 409

    # A withdrawal frees the place: Ali can ask again, and Sara can take back
    # a submitted one.
    again = (await _ask(client, ali, sara, job_id)).json()["id"]
    await client.post(f"{URL}/{again}/submit", headers=sara[0], json={"recommendation": GOOD_TEXT})
    by_sara = await client.post(f"{URL}/{again}/withdraw", headers=sara[0])
    assert by_sara.status_code == 200
    assert by_sara.json()["status"] == "withdrawn"

    # A declined one isn't live.
    third_job = await _job(client, owner, "Data Engineer")
    declined = (await _ask(client, ali, sara, third_job)).json()["id"]
    await client.post(f"{URL}/{declined}/decline", headers=sara[0], json={})
    assert (await client.post(f"{URL}/{declined}/withdraw", headers=ali[0])).status_code == 409


async def test_an_unanswered_request_expires_after_7_days(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await _setup(client, sender)
    request_id = (await _ask(client, ali, sara, job_id)).json()["id"]
    await _expire(request_id)

    shown = (await client.get(f"{URL}/{request_id}", headers=sara[0])).json()
    submit = await client.post(
        f"{URL}/{request_id}/submit", headers=sara[0], json={"recommendation": GOOD_TEXT}
    )
    withdraw = await client.post(f"{URL}/{request_id}/withdraw", headers=ali[0])
    waiting = (
        await client.get(URL, headers=sara[0], params={"as": "endorser", "status": "requested"})
    ).json()
    lapsed = (
        await client.get(URL, headers=sara[0], params={"as": "endorser", "status": "expired"})
    ).json()

    assert shown["status"] == "expired"
    assert submit.status_code == 409
    assert withdraw.status_code == 409
    assert waiting["total"] == 0
    assert [item["id"] for item in lapsed["items"]] == [request_id]
    # An expired request frees the place: Ali can ask again, and the old one stays expired.
    again = await _ask(client, ali, sara, job_id)
    assert again.status_code == 201
    old = (await client.get(f"{URL}/{request_id}", headers=ali[0])).json()
    assert old["status"] == "expired"


async def test_submitting_needs_the_job_still_open(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await _setup(client, sender)
    request_id = (await _ask(client, ali, sara, job_id)).json()["id"]
    await client.post(f"{JOBS_URL}/{job_id}/close", headers=owner, json={})

    submit = await client.post(
        f"{URL}/{request_id}/submit", headers=sara[0], json={"recommendation": GOOD_TEXT}
    )

    assert submit.status_code == 409
    shown = (await client.get(f"{URL}/{request_id}", headers=sara[0])).json()
    assert shown["job"]["status"] == "closed"


# --- privacy ----------------------------------------------------------------


async def test_anyone_else_gets_404(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await _setup(client, sender)
    request_id = (await _ask(client, ali, sara, job_id)).json()["id"]
    zoe = await user(client, "zoe")

    assert (await client.get(f"{URL}/{request_id}", headers=zoe[0])).status_code == 404
    assert (await client.post(f"{URL}/{request_id}/withdraw", headers=zoe[0])).status_code == 404
    decline = await client.post(f"{URL}/{request_id}/decline", headers=zoe[0], json={})
    assert decline.status_code == 404
    assert (await client.get(f"{URL}/{uuid.uuid4()}", headers=ali[0])).status_code == 404
    assert (await client.get(URL, headers=zoe[0], params={"as": "endorser"})).json()["total"] == 0


async def test_only_the_endorser_reads_the_cv_and_only_while_the_request_waits(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, storage: MemoryStorage
) -> None:
    _, job_id, ali, sara = await _setup(client, sender)
    request_id = (await _ask(client, ali, sara, job_id)).json()["id"]

    no_cv_yet = await client.get(f"{URL}/{request_id}/cv", headers=sara[0])
    await client.put(CV_URL, headers=ali[0], files={"file": ("ali-cv.pdf", PDF, "application/pdf")})
    by_sara = await client.get(f"{URL}/{request_id}/cv", headers=sara[0])
    by_ali = await client.get(f"{URL}/{request_id}/cv", headers=ali[0])
    await client.post(
        f"{URL}/{request_id}/submit", headers=sara[0], json={"recommendation": GOOD_TEXT}
    )
    after_answer = await client.get(f"{URL}/{request_id}/cv", headers=sara[0])

    assert no_cv_yet.status_code == 404
    assert by_sara.status_code == 200
    assert by_sara.content == PDF
    assert by_sara.headers["cache-control"] == "private, no-store"
    assert "ali-cv.pdf" in by_sara.headers["content-disposition"]
    assert by_ali.status_code == 404
    assert after_answer.status_code == 409


# --- notices, limits and lists ------------------------------------------------


async def test_a_failed_email_still_creates_the_request(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await _setup(client, sender)
    sender.fail_next = True

    response = await _ask(client, ali, sara, job_id)

    assert response.status_code == 201
    assert await _titles(client, sara) == ["Ali asked you for a recommendation"]


async def test_requests_are_rate_limited(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, limiter: RateLimiter
) -> None:
    _, job_id, ali, sara = await _setup(client, sender)
    for _ in range(RECOMMENDATION_REQUESTS_PER_USER.max_attempts):
        await limiter.hit(RECOMMENDATION_REQUESTS_PER_USER, ali[1])

    response = await _ask(client, ali, sara, job_id)

    assert response.status_code == 429


async def test_the_list_is_paged_newest_first_and_needs_no_extra_queries_per_row(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner = await garner_owner(client, sender)
    job_id = await _job(client, owner)
    ali = await user(client, "ali")
    asked = []
    for n in range(6):
        friend = await user(client, f"friend{n}")
        await connect(client, ali, friend)
        asked.append((await _ask(client, ali, friend, job_id)).json()["id"])

    first = (await client.get(URL, headers=ali[0], params={"as": "candidate", "limit": 4})).json()
    rest = (
        await client.get(URL, headers=ali[0], params={"as": "candidate", "limit": 4, "offset": 4})
    ).json()
    with_six = await count_queries(client, URL, ali[0], **{"as": "candidate"})
    with_two = await count_queries(client, URL, ali[0], **{"as": "candidate", "limit": "2"})

    assert first["total"] == 6
    assert [item["id"] for item in first["items"] + rest["items"]] == asked[::-1]
    assert with_six == with_two


async def test_the_list_needs_a_side_and_a_sign_in(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    ali = await user(client, "ali")

    assert (await client.get(URL, headers=ali[0])).status_code == 422
    assert (await client.get(URL, params={"as": "candidate"})).status_code == 401
    assert (await client.post(REQUESTS_URL, json={})).status_code == 401


# --- the database's own guards -----------------------------------------------


async def test_the_database_refuses_a_second_live_row_and_a_self_endorsement(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await _setup(client, sender)
    row = {
        "type": "recommendation",
        "initiated_by": "candidate",
        "job_id": uuid.UUID(job_id),
        "candidate_id": uuid.UUID(ali[1]),
        "endorser_id": uuid.UUID(sara[1]),
    }

    async with SessionLocal() as session:
        session.add(Endorsement(**row, status="withdrawn"))
        session.add(Endorsement(**row, status="requested"))
        await session.commit()  # a withdrawn row doesn't hold the place

        session.add(Endorsement(**row, status="submitted"))
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()

        session.add(Endorsement(**{**row, "endorser_id": uuid.UUID(ali[1])}, status="requested"))
        with pytest.raises(IntegrityError):
            await session.commit()
