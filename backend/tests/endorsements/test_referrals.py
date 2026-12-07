"""Employee referrals (ADR 0032): who may give one, both ways in, the monthly
limit, the reference code and bonus flag, and that referrals and
recommendations stay apart. The flow itself is shared with recommendations and
tested there."""

import pytest
from httpx import AsyncClient

from tests.connections.helpers import PROFILE_URL, connect, count_queries, user, verify
from tests.connections.helpers import URL as CONNECTIONS_URL
from tests.endorsements.helpers import (
    GOOD_TEXT,
    JOBS_URL,
    NOTIFICATIONS_URL,
    Person,
    open_job,
    recommend,
    setup,
)
from tests.endorsements.helpers import URL as RECOMMENDATIONS_URL
from tests.fakes import RecordingSender

URL = "/api/v1/referrals"
REQUESTS_URL = f"{URL}/requests"
OPTIONS_URL = f"{URL}/options"
COMPANY_URL = "/api/v1/companies/me"

pytestmark = pytest.mark.usefixtures("clean_users_table")


async def employed(person: Person, email: str = "sara@garner.com") -> None:
    """A confirmed work email: what makes someone able to refer."""
    await verify(person[1], "employer", email)


async def ask(client: AsyncClient, candidate: Person, referrer: Person, job_id: str):
    body = {"job_id": job_id, "endorser_id": referrer[1]}
    return await client.post(REQUESTS_URL, headers=candidate[0], json=body)


async def refer(client: AsyncClient, referrer: Person, candidate: Person, job_id: str):
    body = {"job_id": job_id, "candidate_id": candidate[1], "recommendation": GOOD_TEXT}
    return await client.post(URL, headers=referrer[0], json=body)


async def act(client: AsyncClient, person: Person, referral_id: str, action: str, **body):
    return await client.post(f"{URL}/{referral_id}/{action}", headers=person[0], json=body)


async def test_a_candidate_asks_an_employee_who_submits(
    client: AsyncClient, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    await employed(sara)

    asked = await ask(client, ali, sara, job_id)
    assert asked.status_code == 201
    assert asked.json()["status"] == "requested"
    assert asked.json()["reference_code"] is None
    assert sender.sent[-1]["subject"] == "Ali asked you for a referral"

    referral_id = asked.json()["id"]
    done = await act(client, sara, referral_id, "submit", recommendation=GOOD_TEXT)
    assert done.status_code == 200
    body = done.json()
    assert body["status"] == "submitted"
    assert body["reference_code"].startswith("REF-")
    assert len(body["reference_code"]) == 10
    assert body["bonus_eligible"] is False

    seen = (await client.get(f"{URL}/{referral_id}", headers=ali[0])).json()
    assert seen["reference_code"] == body["reference_code"]
    notices = (await client.get(NOTIFICATIONS_URL, headers=ali[0])).json()["items"]
    assert notices[0]["title"] == "Sara referred you"
    assert notices[0]["link"] == f"/referrals/{referral_id}"


async def test_only_a_verified_employee_of_the_company_can_refer(
    client: AsyncClient, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)

    refused = await ask(client, ali, sara, job_id)
    assert refused.status_code == 422
    assert "work email" in refused.json()["detail"]

    # Another company's address, and a look-alike of this one.
    await employed(sara, "sara@elsewhere.com")
    await employed(sara, "sara@notgarner.com")
    assert (await ask(client, ali, sara, job_id)).status_code == 422
    offered = await refer(client, sara, ali, job_id)
    assert offered.status_code == 422
    assert offered.json()["detail"] == "Verify your Garner work email to refer someone there"

    # A subdomain of the company's counts.
    await employed(sara, "sara@pk.garner.com")
    assert (await ask(client, ali, sara, job_id)).status_code == 201


async def test_a_company_can_switch_referrals_off(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    await employed(sara)
    asked = (await ask(client, ali, sara, job_id)).json()
    await client.patch(COMPANY_URL, headers=owner, json={"employees_can_refer": False})

    # Checked again when it is written, not only when it was asked for.
    done = await act(client, sara, asked["id"], "submit", recommendation=GOOD_TEXT)
    assert done.status_code == 422
    assert done.json()["detail"] == "Garner doesn't take employee referrals"
    options = await client.get(OPTIONS_URL, headers=ali[0], params={"job_id": job_id})
    assert options.json() == {"accepts_referrals": False, "can_refer": False, "referrers": []}


async def test_an_offer_needs_consent_and_a_connection_still_there(
    client: AsyncClient, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    await employed(sara)

    offered = await refer(client, sara, ali, job_id)
    assert offered.status_code == 201
    assert offered.json()["status"] == "awaiting_consent"
    assert offered.json()["reference_code"].startswith("REF-")
    assert offered.json()["bonus_eligible"] is None

    await client.delete(f"{CONNECTIONS_URL}/{sara[1]}", headers=ali[0])
    late = await act(client, ali, offered.json()["id"], "accept")
    assert late.status_code == 409
    assert late.json()["detail"] == "This referral can no longer be sent to the company"


async def test_the_bonus_is_fixed_when_it_reaches_the_company(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    await employed(sara)
    marked = await client.patch(
        f"{JOBS_URL}/{job_id}", headers=owner, json={"referral_bonus": True}
    )
    assert marked.json()["referral_bonus"] is True

    offered = (await refer(client, sara, ali, job_id)).json()
    accepted = await act(client, ali, offered["id"], "accept")
    assert accepted.json()["status"] == "submitted"
    assert accepted.json()["bonus_eligible"] is True

    await client.patch(f"{JOBS_URL}/{job_id}", headers=owner, json={"referral_bonus": False})
    later = await client.get(f"{URL}/{offered['id']}", headers=sara[0])
    assert later.json()["bonus_eligible"] is True


async def test_the_monthly_limit_counts_what_was_written_even_if_withdrawn(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    await employed(sara)
    await client.patch(PROFILE_URL, headers=sara[0], json={"monthly_referral_limit": 3})
    jobs = [job_id] + [await open_job(client, owner, f"Engineer {n}") for n in range(3)]

    first = (await refer(client, sara, ali, jobs[0])).json()
    assert (await refer(client, sara, ali, jobs[1])).status_code == 201
    asked = (await ask(client, ali, sara, jobs[2])).json()
    done = await act(client, sara, asked["id"], "submit", recommendation=GOOD_TEXT)
    assert done.status_code == 200
    await act(client, sara, first["id"], "withdraw")

    over = await refer(client, sara, ali, jobs[3])
    assert over.status_code == 409
    assert over.json()["detail"] == "You've reached your limit of 3 referrals this month"

    # Asking costs nothing; writing is what is limited, until the limit is cleared.
    waiting = (await ask(client, ali, sara, jobs[3])).json()
    blocked = await act(client, sara, waiting["id"], "submit", recommendation=GOOD_TEXT)
    assert blocked.status_code == 409
    await client.patch(PROFILE_URL, headers=sara[0], json={"monthly_referral_limit": None})
    allowed = await act(client, sara, waiting["id"], "submit", recommendation=GOOD_TEXT)
    assert allowed.status_code == 200


async def test_referrals_and_recommendations_stay_apart(
    client: AsyncClient, sender: RecordingSender
) -> None:
    owner, job_id, ali, sara = await setup(client, sender)
    await employed(sara)
    recommendation = (await recommend(client, sara, ali, job_id)).json()
    referral = (await refer(client, sara, ali, job_id)).json()
    await act(client, ali, referral["id"], "accept")

    for url, mine, other in (
        (URL, referral, recommendation),
        (RECOMMENDATIONS_URL, recommendation, referral),
    ):
        listed = await client.get(url, headers=ali[0], params={"as": "candidate"})
        assert [item["id"] for item in listed.json()["items"]] == [mine["id"]]
        assert (await client.get(f"{url}/{other['id']}", headers=ali[0])).status_code == 404
        withdrawn = await client.post(f"{url}/{other['id']}/withdraw", headers=ali[0])
        assert withdrawn.status_code == 404

    # The company sees only what reached it: the accepted referral, not the
    # recommendation still waiting.
    company = await client.get(f"{JOBS_URL}/{job_id}/recommendations", headers=owner)
    assert [item["id"] for item in company.json()["items"]] == [referral["id"]]


async def test_options_lists_connections_who_work_there(
    client: AsyncClient, sender: RecordingSender
) -> None:
    _, job_id, ali, sara = await setup(client, sender)
    omar, zoya = await user(client, "omar"), await user(client, "zoya")
    await connect(client, omar, ali)
    await employed(sara)
    await employed(zoya, "zoya@garner.com")  # works there, but not connected

    options = await client.get(OPTIONS_URL, headers=ali[0], params={"job_id": job_id})
    assert options.status_code == 200
    assert options.json()["can_refer"] is False
    assert [person["full_name"] for person in options.json()["referrers"]] == ["Sara"]
    mine = await client.get(OPTIONS_URL, headers=sara[0], params={"job_id": job_id})
    assert mine.json()["can_refer"] is True

    before = await count_queries(client, OPTIONS_URL, ali[0], job_id=job_id)
    await employed(omar, "omar@garner.com")
    assert await count_queries(client, OPTIONS_URL, ali[0], job_id=job_id) == before
