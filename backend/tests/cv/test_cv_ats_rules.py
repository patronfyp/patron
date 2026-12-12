"""The builder's ATS rules judge what a CV says, not just that a section exists."""

from app.modules.cvs import ats_checks
from app.modules.cvs.schemas import CvData

GOOD_SUMMARY = (
    "Backend developer finishing a computer science degree, working mainly in Python and "
    "Django. Built a reporting endpoint during an internship and a marketplace used by 300 "
    "students. Looking for a junior backend role where clear APIs and tested code matter."
)
GOOD = {
    "basics": {
        "email": "ali@example.com",
        "phone": "+923001234567",
        "links": ["linkedin.com/in/ali", "github.com/ali"],
    },
    "summary": GOOD_SUMMARY,
    "experience": [
        {
            "title": "Backend Intern",
            "start": "2025-06",
            "end": "2025-08",
            "bullets": ["Built an endpoint used by 40 staff", "Cut a query from 4s to 300 ms"],
        }
    ],
    "projects": [{"title": "Marketplace", "bullets": ["Wrote 120 tests", "Served 300 students"]}],
    "education": [{"title": "BS Computer Science", "end": "2026"}],
    "skills": ["Python", "Django", "PostgreSQL", "Docker", "Git", "Redis", "REST", "Linux"],
}


def _report(data: dict, words: int = 300) -> dict[str, ats_checks.Check]:
    return {check.label: check for check in ats_checks.checks(CvData.model_validate(data), words)}


def _with(**changes) -> dict:
    return {**GOOD, **changes}


def _job(**changes) -> dict:
    return _with(experience=[{**GOOD["experience"][0], **changes}])


def test_a_complete_cv_scores_full_marks() -> None:
    report = _report(GOOD)

    assert {c.label: c.points for c in report.values() if c.points != c.max_points} == {}
    assert sum(c.points for c in report.values()) == 100
    assert all(c.tip is None for c in report.values())


def test_the_points_of_all_rules_add_up_to_100() -> None:
    assert sum(check.max_points for check in _report({}, 0).values()) == 100


def test_an_empty_cv_scores_nothing_and_says_what_to_do() -> None:
    report = _report({}, 0)

    assert sum(c.points for c in report.values()) == 0
    assert all(c.tip for c in report.values())


def test_a_one_line_summary_is_not_full_marks() -> None:
    summary = _report(_with(summary="Backend developer who likes clear APIs."))["Summary"]

    assert summary.points < 8
    assert "6 words" in summary.tip
    assert "two sentences" in summary.tip
    assert "Python, Django" in summary.tip


def test_a_long_enough_summary_still_has_to_name_skills() -> None:
    vague = "I am a hardworking person who wants to grow. " * 5

    summary = _report(_with(summary=vague))["Summary"]

    assert summary.points == 11
    assert "Name at least two of your skills" in summary.tip


def test_a_job_without_dates_or_with_one_bullet_is_named() -> None:
    undated = _report(_job(start=None))["Experience"]
    assert undated.points == 10
    assert "start and end month of “Backend Intern”" in undated.tip

    # A current job needs no end month.
    assert _report(_job(end=None, current=True))["Experience"].points == 20

    thin = _report(_job(bullets=["Built an endpoint for 40 staff"]))["Experience"]
    assert thin.points < 20
    assert "“Backend Intern” at least two bullet points" in thin.tip


def test_a_bullet_that_describes_a_duty_is_not_a_strong_verb() -> None:
    verbs = _report(_job(bullets=["Worked on the API for 40 staff", "Built 3 tools"]))[
        "Strong verbs"
    ]

    assert verbs.points < 10
    assert "Worked on the API for…" in verbs.tip


def test_results_need_numbers_and_a_year_is_not_one() -> None:
    plain = _job(bullets=["Built the API in 2025", "Wrote the documentation"])
    plain["projects"] = []

    results = _report(plain)["Measurable results"]

    assert results.points == 0
    assert "0 of 3" in results.tip
    assert "Built the API in 2025" in results.tip


def test_few_skills_no_linkedin_and_a_short_cv_each_cost_points() -> None:
    basics = {**GOOD["basics"], "links": ["github.com/ali"]}
    report = _report(_with(skills=["Python", "Django"], basics=basics), words=145)

    assert report["Skills"].points == 3
    assert report["Contact details"].points == 8
    assert "LinkedIn" in report["Contact details"].tip
    assert report["Length"].points == 0
    assert "145 words" in report["Length"].tip


def test_a_student_with_projects_but_no_job_is_not_scored_as_empty() -> None:
    experience = _report(_with(experience=[]))["Experience"]

    assert experience.points == 15
    assert "work or internship experience" in experience.tip
