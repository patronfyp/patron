"""The match score's rules (#142, ADR 0029), without a database."""

from app.modules.jobs.matching import Candidate, candidate_from, match
from app.modules.jobs.models import Job
from app.modules.profiles.models import Profile


def _candidate(**changes) -> Candidate:
    fields = {
        "skills": frozenset({"python", "fastapi"}),
        "work_mode": None,
        "locations": (),
        "salary_min": None,
        "salary_max": None,
        "headline": None,
    }
    return Candidate(**{**fields, **changes})


def _job(**changes) -> Job:
    fields = {
        "skills": ["Python", "FastAPI"],
        "location": "Lahore",
        "work_mode": "on_site",
        "salary_min": None,
        "salary_max": None,
    }
    return Job(**{**fields, **changes})


def test_the_skills_the_job_lists_are_what_counts() -> None:
    result = match(_job(skills=["Python", "FastAPI", "Redis", "Docker"]), _candidate())

    assert result.score == 50
    assert result.matched_skills == ["Python", "FastAPI"]
    assert result.missing_skills == ["Redis", "Docker"]


def test_skills_match_whatever_the_case() -> None:
    result = match(_job(skills=["PYTHON", "fastApi"]), _candidate())

    assert result.score == 100
    assert result.missing_skills == []


def test_there_is_no_score_without_candidate_skills_or_job_skills() -> None:
    assert match(_job(), None) is None
    assert match(_job(skills=[]), _candidate()) is None
    # A profile with no skills isn't a candidate to score.
    assert candidate_from(Profile(skills=[])) is None
    assert candidate_from(None) is None


def test_a_remote_job_fits_any_place_and_others_need_a_named_place() -> None:
    remote = _job(work_mode="remote", location="Anywhere")
    nearby = _candidate(locations=("lahore",))
    far = _candidate(locations=("karachi",))

    # Skills 60 and location 15 (and no work mode on either side that counts).
    assert match(remote, far).score == 100
    assert match(_job(), nearby).score == 100
    assert match(_job(), far).score == 80  # 60 of 75
    # A part with no data on the candidate's side is left out, not counted as a miss.
    assert match(_job(), _candidate()).score == 100


def test_a_place_matches_when_either_contains_the_other() -> None:
    candidate = _candidate(locations=("lahore",))

    assert match(_job(location="Lahore, Pakistan"), candidate).score == 100
    assert match(_job(location="Lahore"), _candidate(locations=("lahore, pakistan",))).score == 100


def test_work_mode_is_full_for_the_same_half_for_hybrid_and_none_for_opposites() -> None:
    on_site, hybrid, remote = "on_site", "hybrid", "remote"

    # 60 skills + 15 work mode = 75 possible.
    assert match(_job(work_mode=on_site), _candidate(work_mode=on_site)).score == 100
    assert match(_job(work_mode=hybrid), _candidate(work_mode=on_site)).score == 90  # 67.5 of 75
    assert match(_job(work_mode=on_site), _candidate(work_mode=hybrid)).score == 90
    assert match(_job(work_mode=on_site), _candidate(work_mode=remote)).score == 80  # 60 of 75


def test_salary_counts_when_the_ranges_overlap_and_a_missing_end_is_open() -> None:
    job = _job(salary_min=400, salary_max=600)

    assert match(job, _candidate(salary_min=500, salary_max=700)).score == 100
    assert match(job, _candidate(salary_min=700)).score == 86  # too high: 60 of 70
    assert match(job, _candidate(salary_max=300)).score == 86  # too low
    assert match(job, _candidate(salary_min=550)).score == 100  # no upper bound
    # Nothing on one side: left out.
    assert match(_job(), _candidate(salary_min=500)).score == 100
    assert match(job, _candidate()).score == 100


def test_every_part_together() -> None:
    job = _job(
        skills=["Python", "FastAPI", "Redis"],
        location="Lahore",
        work_mode="hybrid",
        salary_min=450,
        salary_max=550,
    )
    candidate = _candidate(
        work_mode="hybrid", locations=("lahore",), salary_min=400, salary_max=600
    )

    # Skills 2/3 of 60, location 15, work mode 15, salary 10.
    assert match(job, candidate).score == 80


def test_halves_round_up() -> None:
    skills = [f"s{n}" for n in range(8)]
    candidate = _candidate(skills=frozenset(skills[:5]))

    # 5 of 8 skills is 62.5.
    assert match(_job(skills=skills), candidate).score == 63


def test_the_candidate_comes_from_the_profile() -> None:
    profile = Profile(
        skills=["Python", "FastAPI"],
        work_mode="remote",
        preferred_locations=[" Lahore ", ""],
        city="Karachi",
        salary_min=300,
        salary_max=500,
        headline="Backend developer",
    )

    candidate = candidate_from(profile)

    assert candidate.skills == frozenset({"python", "fastapi"})
    assert candidate.work_mode == "remote"
    # Named places win over the city, trimmed and lowercased.
    assert candidate.locations == ("lahore",)
    assert candidate.headline == "Backend developer"
    # With no named place, the city stands in.
    assert candidate_from(
        Profile(skills=["Go"], preferred_locations=[], city="Karachi")
    ).locations == ("karachi",)
