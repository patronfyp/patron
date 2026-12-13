""" "Write with AI" on a CV: one call for the whole CV, and nothing invented or
unaligned gets through (ADR 0027)."""

import json
import uuid

from httpx import AsyncClient

from app.modules.cvs import ai_write
from app.modules.cvs.schemas import CvData, WriteAnswer
from tests.connections.helpers import user
from tests.cv.test_cv_pdf import CVS, _cv
from tests.fakes import FakeLLM

DATA = {
    "basics": {
        "full_name": "Ali Khan",
        "email": "ali@example.com",
        "phone": "+923001234567",
        "links": ["github.com/ali-khan"],
        "headline": "Backend developer",
    },
    "summary": "I like APIs.",
    "skills": ["Python", "Django"],
    "experience": [
        {
            "title": "Backend Intern",
            "organisation": "Nexa",
            "bullets": ["Ali Khan did reports, mail ali@example.com", "Made a query faster by 90%"],
        }
    ],
    "projects": [{"title": "Marketplace", "bullets": []}],
}


def _draft(**changes) -> dict:
    return {
        "summary": "Backend developer working with Python and Django.",
        "entries": [
            {
                "id": "experience-0",
                "bullets": ["Built the reports", "Cut a query's time by 90%"],
            }
        ],
        "questions": ["How many people used the reports?"],
        **changes,
    }


def _check(draft: dict, answers: list[WriteAnswer] | None = None):
    data = CvData.model_validate(DATA)
    answers = answers or []
    told = json.dumps(ai_write.facts(data, answers))
    return ai_write.check(data, answers, ai_write.WriteDraft.model_validate(draft), told)


def test_a_good_answer_comes_through_next_to_what_was_there() -> None:
    result = _check(_draft())

    assert result.summary == "Backend developer working with Python and Django."
    [entry] = result.entries
    assert (entry.section, entry.index, entry.title) == ("experience", 0, "Backend Intern")
    assert entry.before == DATA["experience"][0]["bullets"]
    assert entry.after == ["Built the reports", "Cut a query's time by 90%"]
    assert result.questions == ["How many people used the reports?"]


def test_an_invented_number_is_thrown_away() -> None:
    result = _check(
        _draft(
            summary="Backend developer with 5 years of Python.",
            entries=[{"id": "experience-0", "bullets": ["Built 12 reports", "Cut time by 90%"]}],
        )
    )

    assert result.summary is None
    assert result.entries == []


def test_a_number_the_person_answered_with_is_allowed() -> None:
    answers = [WriteAnswer(question="How many used it?", answer="About 40 staff")]

    result = _check(
        _draft(
            entries=[
                {
                    "id": "experience-0",
                    "bullets": ["Built reports for 40 staff", "Cut time by 90%"],
                },
                {"id": "projects-0", "bullets": ["Built a marketplace used by 40 staff"]},
            ]
        ),
        answers,
    )

    assert [entry.title for entry in result.entries] == ["Backend Intern", "Marketplace"]
    assert result.entries[1].before == []


def test_bullets_must_line_up_with_the_originals() -> None:
    for bullets in (["Only one now"], ["One", "Two", "An extra one"], ["Fine", "[name] did it"]):
        result = _check(_draft(entries=[{"id": "experience-0", "bullets": bullets}]))
        assert result.entries == [], bullets


def test_nothing_is_written_for_an_empty_entry_without_an_answer() -> None:
    result = _check(_draft(entries=[{"id": "projects-0", "bullets": ["Built a marketplace"]}]))

    assert result.entries == []


def test_an_entry_the_model_made_up_is_ignored() -> None:
    result = _check(_draft(entries=[{"id": "experience-7", "bullets": ["Ran the company"]}]))

    assert result.entries == []


async def test_it_needs_a_token(client: AsyncClient) -> None:
    response = await client.post(f"{CVS}/{uuid.uuid4()}/ai/write", json={})

    assert response.status_code == 401


async def test_the_whole_cv_goes_in_one_call_without_names_or_contacts(
    client: AsyncClient, clean_users_table: None, clean_ai_cache: None, llm: FakeLLM
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali, DATA)
    llm.reply(_draft())

    response = await client.post(f"{CVS}/{cv['id']}/ai/write", headers=ali, json={})

    assert response.status_code == 200, response.text
    assert response.json()["entries"][0]["title"] == "Backend Intern"
    [call] = llm.calls
    for private in ("Ali Khan", "ali@example.com", "+923001234567", "github.com/ali-khan"):
        assert private not in call["user"]
    for wanted in ("Backend Intern", "Marketplace", "Django", "did reports"):
        assert wanted in call["user"]
    # Nothing was saved.
    saved = (await client.get(f"{CVS}/{cv['id']}", headers=ali)).json()
    assert saved["data"]["summary"] == "I like APIs."


async def test_someone_elses_cv_is_not_found_and_asks_nothing(
    client: AsyncClient, clean_users_table: None, llm: FakeLLM
) -> None:
    ali, _ = await user(client, "ali")
    sara, _ = await user(client, "sara")
    cv = await _cv(client, ali, DATA)

    response = await client.post(f"{CVS}/{cv['id']}/ai/write", headers=sara, json={})

    assert response.status_code == 404
    assert llm.calls == []


async def test_it_says_so_when_the_ai_is_down(
    client: AsyncClient, clean_users_table: None, clean_ai_cache: None, llm: FakeLLM
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali, DATA)
    llm.fail_next = True

    response = await client.post(f"{CVS}/{cv['id']}/ai/write", headers=ali, json={})

    assert response.status_code == 503


def test_a_tool_the_entry_never_mentioned_is_thrown_away() -> None:
    # Django is one of their skills, but nothing says the internship used it.
    bullets = ["Built the reports with Django", "Cut a query's time by 90%"]

    result = _check(_draft(entries=[{"id": "experience-0", "bullets": bullets}]))

    assert result.entries == []


def test_a_question_names_the_entry_not_its_internal_id() -> None:
    result = _check(_draft(questions=["For experience-0, who used it?", "A", "B", "C"]))

    assert result.questions == ["For Backend Intern, who used it?", "A", "B"]


NOTES = (
    "I interned at Nexa Labs from June 2025 doing backend work in Django, fixed slow queries. "
    "Also built a campus marketplace with PostgreSQL used by 300 students."
)


def _built(**changes) -> dict:
    return {
        "summary": "Backend developer who works with Django.",
        "experience": [
            {
                "title": "Backend Intern",
                "organisation": "Nexa Labs",
                "start": "2025-06",
                "bullets": ["Fixed slow queries in Django"],
            }
        ],
        "projects": [
            {
                "title": "Campus marketplace",
                "organisation": "PostgreSQL, Kubernetes",
                "bullets": ["Built a marketplace used by 300 students"],
            }
        ],
        "skills": ["Django", "PostgreSQL", "Kubernetes"],
        **changes,
    }


def _build(draft: dict):
    return ai_write.check_build(ai_write.BuildDraft.model_validate(draft), NOTES)


def test_what_they_wrote_becomes_cv_entries() -> None:
    result = _build(_built())

    [job] = result.experience
    assert (job.title, job.organisation, job.start) == ("Backend Intern", "Nexa Labs", "2025-06")
    assert job.bullets == ["Fixed slow queries in Django"]
    assert result.skills == ["Django", "PostgreSQL"]
    # Kubernetes was never mentioned.
    assert result.projects[0].organisation == "PostgreSQL"


def test_an_employer_number_or_date_they_never_wrote_is_dropped() -> None:
    result = _build(
        _built(
            summary="Developer with 5 years of experience.",
            experience=[
                {
                    "title": "Engineer",
                    "organisation": "Google",
                    "start": "2019-01",
                    "bullets": ["Cut costs by 70%", "Wrote services"],
                }
            ],
        )
    )

    [job] = result.experience
    assert (job.organisation, job.start, job.bullets) == ("", None, ["Wrote services"])
    assert result.summary is None


async def test_building_sends_their_words_without_their_name(
    client: AsyncClient, clean_users_table: None, clean_ai_cache: None, llm: FakeLLM
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali, {"skills": ["Python"]})
    llm.reply(_built())

    response = await client.post(
        f"{CVS}/{cv['id']}/ai/build", headers=ali, json={"notes": f"I am Ali. {NOTES}"}
    )

    assert response.status_code == 200, response.text
    assert response.json()["experience"][0]["organisation"] == "Nexa Labs"
    assert "Ali" not in llm.calls[0]["user"]


async def test_too_little_to_work_with_is_refused(
    client: AsyncClient, clean_users_table: None, llm: FakeLLM
) -> None:
    ali, _ = await user(client, "ali")
    cv = await _cv(client, ali, {})

    response = await client.post(f"{CVS}/{cv['id']}/ai/build", headers=ali, json={"notes": "hi"})

    assert response.status_code == 422
    assert llm.calls == []
