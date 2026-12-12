"""The match score's skill names, title and experience parts (ADR 0029), without
a database."""

from datetime import date

import pytest

from app.modules.cvs.experience import years_of_experience
from app.modules.cvs.schemas import CvData
from app.modules.jobs.matching import Candidate, candidate_from, canonical, match
from app.modules.jobs.models import Job
from app.modules.profiles.models import Profile


def _candidate(**changes) -> Candidate:
    fields = {
        "skills": frozenset({"python"}),
        "work_mode": None,
        "locations": (),
        "salary_min": None,
        "salary_max": None,
        "headline": None,
    }
    return Candidate(**{**fields, **changes})


def _job(**changes) -> Job:
    fields = {
        "title": "Backend Engineer",
        "skills": ["Python"],
        "location": "Lahore",
        "work_mode": "on_site",
        "level": None,
    }
    return Job(**{**fields, **changes})


# --- the same skill, spelled differently ---------------------------------------


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("JS", "JavaScript"),
        ("Node", "Node.js"),
        ("node js", "NodeJS"),
        ("React.js", "ReactJS"),
        ("Postgres", "PostgreSQL"),
        ("K8s", "Kubernetes"),
        ("REST APIs", "RESTful API"),
        ("C Sharp", "C#"),
    ],
)
def test_different_spellings_are_the_same_skill(one: str, other: str) -> None:
    assert canonical(one) == canonical(other)


def test_different_skills_stay_different() -> None:
    assert canonical("Java") != canonical("JavaScript")
    assert canonical("C") != canonical("C++") != canonical("C#")
    assert canonical("Go") == canonical("Golang")


def test_a_skill_written_another_way_still_counts() -> None:
    profile = Profile(skills=["JS", "Node", "Postgres"])

    result = match(
        _job(skills=["JavaScript", "Node.js", "PostgreSQL", "Redis"]), candidate_from(profile)
    )

    assert result.matched_skills == ["JavaScript", "Node.js", "PostgreSQL"]
    assert result.missing_skills == ["Redis"]


# --- the job's title against theirs ---------------------------------------------


def _title_score(job_title: str, *titles: str) -> int:
    """The score with only skills (all matched) and a title: 60 and 15 of 75, so
    a full title fit is 100 and none is 80."""
    return match(_job(title=job_title), _candidate(titles=titles)).score


def test_a_title_that_says_the_same_job_fits_fully() -> None:
    assert _title_score("Senior Back-end Engineer", "Python Backend Developer") == 100


def test_a_title_sharing_half_its_words_fits_half() -> None:
    # {frontend, developer} against {backend, developer}: one of two.
    assert _title_score("Frontend Developer", "Backend Developer") == 90


def test_an_unrelated_title_adds_nothing() -> None:
    assert _title_score("Office Manager", "Backend Developer") == 80


def test_the_better_of_their_titles_counts() -> None:
    assert _title_score("Data Analyst", "Student", "Data Analyst Intern") == 100


def test_no_title_on_either_side_is_left_out() -> None:
    assert match(_job(title="Backend Engineer"), _candidate()).score == 100
    assert match(_job(title="Senior"), _candidate(titles=("Developer",))).score == 100


# --- the job's level against their years ----------------------------------------


def _experience_score(level: str, years: float | None) -> int:
    """Skills fully matched (60) and the experience part (10): 100 for a full
    fit, 94 for half, 86 for none."""
    return match(_job(level=level), _candidate(years_experience=years)).score


@pytest.mark.parametrize(
    ("level", "years", "score"),
    [
        ("mid", 3, 100),  # inside 2 to 5
        ("mid", 1.5, 93),  # half a year under: half
        ("mid", 0, 86),  # two years under: none
        ("mid", 6, 93),  # a year over the top is within two: half
        ("mid", 12, 86),  # far over: none
        ("senior", 2, 86),
        ("junior", 0, 100),
        ("intern", 0.5, 100),
        ("lead", 8, 100),
    ],
)
def test_years_against_the_level(level: str, years: float, score: int) -> None:
    assert _experience_score(level, years) == score


def test_no_years_or_no_level_leaves_the_part_out() -> None:
    assert _experience_score("senior", None) == 100
    assert match(_job(level=None), _candidate(years_experience=0)).score == 100


# --- years from a CV -----------------------------------------------------------

TODAY = date(2026, 12, 9)


def _cv(*entries: dict) -> CvData:
    return CvData.model_validate({"experience": list(entries)})


def test_years_are_the_months_between_start_and_end() -> None:
    cv = _cv({"title": "Dev", "start": "2022-01", "end": "2024-01"})

    assert years_of_experience(cv, TODAY) == 2


def test_a_current_job_runs_to_today() -> None:
    cv = _cv({"title": "Dev", "start": "2025-12", "current": True})

    assert years_of_experience(cv, TODAY) == pytest.approx(1.0)


def test_bare_years_count_the_whole_year() -> None:
    # January 2020 to December 2021 is 23 months.
    assert years_of_experience(_cv({"title": "Dev", "start": "2020", "end": "2021"}), TODAY) == (
        pytest.approx(23 / 12)
    )


def test_overlapping_jobs_are_counted_once() -> None:
    cv = _cv(
        {"title": "A", "start": "2020-01", "end": "2022-01"},
        {"title": "B", "start": "2021-01", "end": "2023-01"},
    )

    assert years_of_experience(cv, TODAY) == 3


def test_a_cv_with_no_dated_work_says_nothing() -> None:
    assert years_of_experience(_cv({"title": "Dev"}), TODAY) is None
    assert years_of_experience(_cv(), TODAY) is None


def test_an_end_before_the_start_is_not_negative_time() -> None:
    cv = _cv({"title": "Dev", "start": "2024-06", "end": "2023-01"})

    assert years_of_experience(cv, TODAY) == 0
