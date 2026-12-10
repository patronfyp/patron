"""Tests for recommending a connection unasked, and the candidate's consent
(#144, Module 5B, ADR 0028)."""

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient

from app.core.rate_limit import RECOMMENDATIONS_OFFERED_PER_USER, RateLimiter
from tests.connections.helpers import user
from tests.endorsements.helpers import (
    GOOD_TEXT,
    JOBS_URL,
    POSTING,
    URL,
    ask,
    expire,
    open_job,
    recommend,
    setup,
    titles,
)
from tests.fakes import MemoryStorage, RecordingSender


async def test_recommending_a_connection_waits_for_their_consent(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)

    response = await recommend(client, sara, ali, job_id)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "awaiting_consent"
    assert body["initiated_by"] == "endorser"
    assert body["my_side"] == "endorser"
    assert body["recommendation"] == GOOD_TEXT
    assert body["candidate"]["full_name"] == "Ali"
    assert body["responded_at"] is None
    expires = datetime.fromisoformat(body["expires_at"])
    assert timedelta(days=6, hours=23) < expires - datetime.now(UTC) <= timedelta(days=7)
    # Ali sees it waiting on him, and was told in the app and by email.
    mine = (await client.get(f"{URL}/{body['id']}", headers=ali[0])).json()
    assert mine["my_side"] == "candidate"
    waiting = (
        await client.get(
            URL, headers=ali[0], params={"as": "candidate", "status": "awaiting_consent"}
        )
    ).json()
    assert [item["id"] for item in waiting["items"]] == [body["id"]]
    assert await titles(client, ali) == ["Sara recommended you"]
    email = sender.sent[-1]
    assert email["to"] == "ali@example.com"
    assert email["subject"] == "Sara recommended you for Backend Engineer"
    assert "only if you agree" in email["body"]
    assert f"/recommendations/{body['id']}" in email["body"]


async def test_only_a_connection_only_an_open_job_and_a_real_recommendation(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    stranger = await user(client, "zoe")
    draft = (
        await client.post(JOBS_URL, headers=owner, json={**POSTING, "title": "Draft role"})
    ).json()["id"]

    yourself = await recommend(client, sara, sara, job_id)
    not_connected = await recommend(client, sara, stranger, job_id)
    on_draft = await recommend(client, sara, ali, draft)
    too_short = await recommend(client, sara, ali, job_id, text="He is good.")

    assert yourself.status_code == 422
    assert not_connected.status_code == 422
    assert on_draft.status_code == 404
    assert too_short.status_code == 422


async def test_accepting_sends_it_on_and_tells_the_endorser(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    offer_id = (await recommend(client, sara, ali, job_id)).json()["id"]

    by_endorser = await client.post(f"{URL}/{offer_id}/accept", headers=sara[0])
    accepted = await client.post(f"{URL}/{offer_id}/accept", headers=ali[0])
    twice = await client.post(f"{URL}/{offer_id}/accept", headers=ali[0])

    assert by_endorser.status_code == 404
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "submitted"
    assert accepted.json()["responded_at"] is not None
    assert twice.status_code == 409
    assert await titles(client, sara) == ["Ali agreed to your recommendation"]


async def test_the_candidate_declines_privately_and_it_is_final_for_the_job(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    offer_id = (await recommend(client, sara, ali, job_id)).json()["id"]

    by_endorser = await client.post(f"{URL}/{offer_id}/decline", headers=sara[0], json={})
    declined = await client.post(
        f"{URL}/{offer_id}/decline", headers=ali[0], json={"reason": "Not looking right now"}
    )

    assert by_endorser.status_code == 404
    assert declined.status_code == 200
    assert declined.json()["status"] == "declined"
    assert declined.json()["decline_reason"] == "Not looking right now"
    seen_by_sara = (await client.get(f"{URL}/{offer_id}", headers=sara[0])).json()
    assert seen_by_sara["status"] == "declined"
    assert seen_by_sara["decline_reason"] is None
    assert await titles(client, sara) == ["Ali declined your recommendation"]
    notices = (await client.get("/api/v1/notifications/me", headers=sara[0])).json()
    assert "Not looking" not in str(notices)
    # Final for this job, both ways round.
    again = await recommend(client, sara, ali, job_id)
    assert again.status_code == 409
    assert again.json()["detail"] == "You can't recommend them for this job"
    assert (await ask(client, ali, sara, job_id)).status_code == 409
    # Accepting after declining is too late.
    assert (await client.post(f"{URL}/{offer_id}/accept", headers=ali[0])).status_code == 409


async def test_a_waiting_recommendation_points_each_side_at_what_to_answer(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    other_job = await open_job(client, owner, "Data Engineer")
    await ask(client, ali, sara, job_id)
    await recommend(client, sara, ali, other_job)

    recommend_over_request = await recommend(client, sara, ali, job_id)
    ask_over_offer = await ask(client, ali, sara, other_job)
    offer_twice = await recommend(client, sara, ali, other_job)

    assert recommend_over_request.status_code == 409
    assert recommend_over_request.json()["detail"] == (
        "They've already asked you about this job: answer their request instead"
    )
    assert ask_over_offer.status_code == 409
    assert ask_over_offer.json()["detail"] == (
        "They've already recommended you for this job: answer it instead"
    )
    assert offer_twice.status_code == 409
    assert offer_twice.json()["detail"] == "You've already recommended them for this job"


async def test_unanswered_consent_expires_after_7_days_and_frees_the_place(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    offer_id = (await recommend(client, sara, ali, job_id)).json()["id"]
    await expire(offer_id)

    shown = (await client.get(f"{URL}/{offer_id}", headers=ali[0])).json()
    accept = await client.post(f"{URL}/{offer_id}/accept", headers=ali[0])
    decline = await client.post(f"{URL}/{offer_id}/decline", headers=ali[0], json={})
    waiting = (
        await client.get(
            URL, headers=ali[0], params={"as": "candidate", "status": "awaiting_consent"}
        )
    ).json()
    lapsed = (
        await client.get(URL, headers=ali[0], params={"as": "candidate", "status": "expired"})
    ).json()

    assert shown["status"] == "expired"
    assert accept.status_code == 409
    assert decline.status_code == 409
    assert waiting["total"] == 0
    assert [item["id"] for item in lapsed["items"]] == [offer_id]
    assert (await recommend(client, sara, ali, job_id)).status_code == 201


async def test_either_side_can_withdraw_while_it_waits_for_consent(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    offer_id = (await recommend(client, sara, ali, job_id)).json()["id"]

    by_sara = await client.post(f"{URL}/{offer_id}/withdraw", headers=sara[0])

    assert by_sara.status_code == 200
    assert by_sara.json()["status"] == "withdrawn"
    assert await titles(client, ali) == [
        "Sara withdrew a recommendation",
        "Sara recommended you",
    ]
    assert (await client.post(f"{URL}/{offer_id}/accept", headers=ali[0])).status_code == 409
    # The place is free again; this time Ali withdraws.
    again = (await recommend(client, sara, ali, job_id)).json()["id"]
    by_ali = await client.post(f"{URL}/{again}/withdraw", headers=ali[0])
    assert by_ali.status_code == 200


async def test_accepting_needs_the_job_still_open(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    offer_id = (await recommend(client, sara, ali, job_id)).json()["id"]
    await client.post(f"{JOBS_URL}/{job_id}/close", headers=owner, json={})

    accept = await client.post(f"{URL}/{offer_id}/accept", headers=ali[0])

    assert accept.status_code == 409


async def test_the_endorser_has_no_cv_access_and_cannot_submit_an_offer(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, storage: MemoryStorage
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    offer_id = (await recommend(client, sara, ali, job_id)).json()["id"]

    cv = await client.get(f"{URL}/{offer_id}/cv", headers=sara[0])
    submit = await client.post(
        f"{URL}/{offer_id}/submit", headers=sara[0], json={"recommendation": GOOD_TEXT}
    )

    # The CV opens only for answering a request (5A.4); an offer was never asked for.
    assert cv.status_code == 409
    assert submit.status_code == 409


async def test_outsiders_get_404(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    offer_id = (await recommend(client, sara, ali, job_id)).json()["id"]
    zoe = await user(client, "zoe")

    assert (await client.get(f"{URL}/{offer_id}", headers=zoe[0])).status_code == 404
    assert (await client.post(f"{URL}/{offer_id}/accept", headers=zoe[0])).status_code == 404
    decline = await client.post(f"{URL}/{offer_id}/decline", headers=zoe[0], json={})
    assert decline.status_code == 404


async def test_a_failed_email_still_creates_it(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    sender.fail_next = True

    response = await recommend(client, sara, ali, job_id)

    assert response.status_code == 201
    assert await titles(client, ali) == ["Sara recommended you"]


async def test_recommending_is_rate_limited_apart_from_asking(
    client: AsyncClient, clean_users_table: None, sender: RecordingSender, limiter: RateLimiter
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    for _ in range(RECOMMENDATIONS_OFFERED_PER_USER.max_attempts):
        await limiter.hit(RECOMMENDATIONS_OFFERED_PER_USER, sara[1])

    offer = await recommend(client, sara, ali, job_id)
    request = await ask(client, sara, ali, await open_job(client, owner, "Data Engineer"))

    assert offer.status_code == 429
    # Asking has its own allowance.
    assert request.status_code == 201
