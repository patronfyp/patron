"""The ATS report on a CV built in the app: the fixed rules run on the text of
the very PDF the CV downloads as."""

import uuid
from datetime import timedelta

import pytest
from httpx import AsyncClient

from app.core.rate_limit import CV_CHECKS_PER_USER, Limit, RateLimiter
from app.modules.cvs import service
from tests.connections.helpers import user
from tests.cv.test_cv_pdf import CVS, FULL, _cv

RULES = [
    "Summary section",
    "Experience section",
    "Education section",
    "Skills section",
    "Measurable results",
    "Bullet points",
    "Length",
    "Contact details",
]


async def _report(client: AsyncClient, headers: dict, cv_id: str):
    return await client.get(f"{CVS}/{cv_id}/ats", headers=headers)


def _points(report: dict) -> dict[str, int]:
    return {check["label"]: check["points"] for check in report["checks"]}


def test_the_limit_is_as_documented() -> None:
    assert CV_CHECKS_PER_USER.max_attempts == 300


async def test_it_needs_a_token(client: AsyncClient) -> None:
    assert (await client.get(f"{CVS}/{uuid.uuid4()}/ats")).status_code == 401


async def test_every_rule_is_listed_and_the_points_add_up_to_the_score(
    client: AsyncClient, clean_users_table: None
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali, FULL)

    response = await _report(client, ali, cv["id"])

    assert response.status_code == 200
    report = response.json()
    assert [check["label"] for check in report["checks"]] == RULES
    assert report["score"] == sum(_points(report).values())
    assert report["pages"] == 1
    assert report["words"] > 30
    points = _points(report)
    # Read back out of the PDF: the headings and the contact line are there.
    assert points["Summary section"] == points["Education section"] == 10
    assert points["Skills section"] == 10
    assert points["Contact details"] == 10
    # A short CV is told so, and how to fix it.
    length = next(check for check in report["checks"] if check["label"] == "Length")
    assert length["points"] < length["max_points"]
    assert "words" in length["tip"]


async def test_it_follows_what_the_cv_says(client: AsyncClient, clean_users_table: None) -> None:
    ali, _ = await user(client, "ali")
    bare = await _cv(client, ali, {"basics": {"full_name": "Ali Khan"}})
    results = {
        **FULL,
        "experience": [
            {
                "title": "Engineer",
                "organisation": "Garner",
                "bullets": [
                    "Cut load time by 40%",
                    "Served 2,000 requests a day",
                    "Saved the team 10 hours a week",
                    "Led 4 engineers",
                    "Wrote the tests",
                ],
            }
        ],
    }
    strong = await _cv(client, ali, results)

    low = (await _report(client, ali, bare["id"])).json()
    high = (await _report(client, ali, strong["id"])).json()

    assert _points(low)["Contact details"] == 0
    assert _points(low)["Summary section"] == 0
    assert _points(high)["Measurable results"] == 20
    assert _points(high)["Bullet points"] == 15
    assert high["score"] > low["score"] + 40


async def test_someone_elses_cv_is_not_found(client: AsyncClient, clean_users_table: None) -> None:
    ali, _ = await user(client, "ali")
    sara, _ = await user(client, "sara")
    cv = await _cv(client, ali, FULL)

    assert (await _report(client, sara, cv["id"])).status_code == 404


async def test_it_is_limited(
    client: AsyncClient,
    clean_users_table: None,
    limiter: RateLimiter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The real limit is 300 an hour; two is enough to see it being applied.
    monkeypatch.setattr(
        service, "CV_CHECKS_PER_USER", Limit("cv-check-user", 2, timedelta(hours=1))
    )
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali, FULL)

    codes = [(await _report(client, ali, cv["id"])).status_code for _ in range(3)]

    assert codes == [200, 200, 429]
