"""What a job pays: the AI's market estimate, checked, beside our own open jobs."""

from httpx import AsyncClient

from app.modules.jobs import salary
from tests.companies.helpers import garner_owner
from tests.connections.helpers import user
from tests.fakes import FakeLLM, RecordingSender

URL = "/api/v1/jobs/ai/salary"


def _job(title, level, skills, low, high):
    return (title, level, skills, low, high)


ROWS = [
    _job("Backend Engineer", "junior", ["Python"], 100, 200),
    _job("Backend Developer", "junior", ["Python"], 120, 220),
    _job("Backend Engineer", "junior", ["Django"], 140, 260),
    _job("Backend Engineer", "senior", ["Python"], 500, 900),
    _job("Graphic Designer", "junior", ["Figma"], 10, 20),
]


def test_the_range_comes_from_similar_jobs_at_that_level() -> None:
    guide = salary.guide(ROWS, title="Backend Engineer", level="junior", skills=[])

    assert (guide.count, guide.low, guide.high, guide.same_level) == (3, 100, 260, True)


def test_with_too_few_at_that_level_all_levels_are_used_and_said_so() -> None:
    guide = salary.guide(ROWS, title="Backend Engineer", level="senior", skills=[])

    assert guide.count == 4
    assert guide.same_level is False


def test_nothing_is_said_below_three_jobs() -> None:
    guide = salary.guide(ROWS, title="Graphic Designer", level=None, skills=[])

    assert (guide.count, guide.low, guide.high) == (1, None, None)


def test_shared_skills_count_when_the_title_does_not() -> None:
    guide = salary.guide(ROWS, title="", level=None, skills=["python"])

    assert guide.count == 3


def test_a_job_with_only_one_end_still_counts() -> None:
    rows = [_job("QA Engineer", None, [], 50, None)] * 3

    guide = salary.guide(rows, title="QA Engineer", level=None, skills=[])

    assert (guide.low, guide.high) == (50, 50)


DRAFT = {"min": 122_000, "max": 181_000, "note": "Lahore pays a little less than Karachi."}


def _checked(low: int, high: int):
    return salary.checked(salary.MarketDraft(min=low, max=high))


def test_an_estimate_is_rounded_to_five_thousand() -> None:
    market = salary.checked(salary.MarketDraft(**DRAFT))

    assert (market.low, market.high) == (120_000, 180_000)


def test_an_estimate_that_makes_no_sense_is_dropped() -> None:
    assert _checked(200_000, 100_000) is None  # backwards
    assert _checked(100, 200) is None  # not a monthly salary
    assert _checked(100_000, 900_000) is None  # too wide to mean anything
    assert _checked(5_000_000, 6_000_000) is None


async def test_it_needs_a_token(client: AsyncClient) -> None:
    assert (await client.post(URL, json={"title": "Engineer"})).status_code == 401


async def test_the_city_and_level_are_what_the_model_is_asked_about(
    client: AsyncClient, clean_users_table: None, clean_ai_cache: None, llm: FakeLLM
) -> None:
    ali, _ = await user(client, "ali")
    llm.reply(DRAFT)
    body = {"title": "Backend Engineer", "location": "Lahore", "level": "junior"}

    response = await client.post(URL, headers=ali, json=body)

    assert response.status_code == 200, response.text
    assert response.json()["market"] == {
        "low": 120_000,
        "high": 180_000,
        "note": "Lahore pays a little less than Karachi.",
    }
    sent = llm.calls[0]["user"]
    for wanted in ("Backend Engineer", "Lahore", "junior"):
        assert wanted in sent


async def test_our_own_open_jobs_are_shown_beside_it_even_with_the_ai_down(
    client: AsyncClient,
    clean_users_table: None,
    clean_ai_cache: None,
    sender: RecordingSender,
    llm: FakeLLM,
) -> None:
    owner = await garner_owner(client, sender)
    posting = {
        "work_mode": "hybrid",
        "description": "Build and run the APIs behind our payments product, with a small team.",
        "job_type": "full_time",
        "level": "junior",
        "salary_min": 100_000,
        "salary_max": 200_000,
    }
    jobs = "/api/v1/companies/me/jobs"
    for index, title in enumerate(["Backend Engineer", "Backend Developer", "Backend Engineer II"]):
        job = await client.post(
            jobs, headers=owner, json={**posting, "title": title, "location": f"City {index}"}
        )
        await client.post(f"{jobs}/{job.json()['id']}/publish", headers=owner, json={})
    await client.post(  # a draft, never published: not counted
        jobs,
        headers=owner,
        json={**posting, "title": "Backend Engineer", "location": "Quetta", "salary_max": 900_000},
    )
    ali, _ = await user(client, "ali")
    llm.fail_next = True

    response = await client.post(
        URL, headers=ali, json={"title": "Backend Engineer", "level": "junior"}
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "market": None,
        "ours": {"count": 3, "low": 100_000, "high": 200_000, "same_level": True},
    }
