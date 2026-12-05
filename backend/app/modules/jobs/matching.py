"""How well a job fits a candidate (Module 10.2, ADR 0029).

Worked out from fields both sides already have: no AI and no extra queries, so
every job card can carry it. The AI only explains a score afterwards.

The skills the job lists are what counts most. Location, work mode and salary
add to it when both sides have said something about them; a part with no data
on either side is left out, never guessed. There is no score at all when the
candidate has no skills or the job lists none, because the rest alone would
say little.
"""

from dataclasses import dataclass

from app.modules.profiles.models import Profile, WorkMode

from .models import Job

SKILLS_WEIGHT = 60
LOCATION_WEIGHT = 15
WORK_MODE_WEIGHT = 15
SALARY_WEIGHT = 10


@dataclass(frozen=True)
class Candidate:
    """What the score needs from a profile. Skills and places are lowercased."""

    skills: frozenset[str]
    work_mode: str | None
    locations: tuple[str, ...]
    salary_min: int | None
    salary_max: int | None
    headline: str | None


@dataclass(frozen=True)
class Match:
    """A score from 0 to 100, and the skills behind it (the job's own spelling)."""

    score: int
    matched_skills: list[str]
    missing_skills: list[str]


def candidate_from(profile: Profile | None) -> Candidate | None:
    """The candidate to score, or None if there is no profile or no skills."""
    if profile is None or not profile.skills:
        return None
    # Where they'd like to work; their city only if they named no place.
    places = profile.preferred_locations or ([profile.city] if profile.city else [])
    return Candidate(
        skills=frozenset(skill.lower() for skill in profile.skills),
        work_mode=profile.work_mode,
        locations=tuple(place.strip().lower() for place in places if place.strip()),
        salary_min=profile.salary_min,
        salary_max=profile.salary_max,
        headline=profile.headline,
    )


def candidate_with_skills(profile: Profile | None, skills: list[str]) -> Candidate | None:
    """The candidate as a CV describes them: the CV's skills, with the profile's
    preferences (#171). None if the CV lists no skills."""
    if not skills:
        return None
    places = []
    if profile is not None:
        places = profile.preferred_locations or ([profile.city] if profile.city else [])
    return Candidate(
        skills=frozenset(skill.lower() for skill in skills),
        work_mode=profile.work_mode if profile else None,
        locations=tuple(place.strip().lower() for place in places if place.strip()),
        salary_min=profile.salary_min if profile else None,
        salary_max=profile.salary_max if profile else None,
        headline=profile.headline if profile else None,
    )


def _location_fit(job: Job, candidate: Candidate) -> float | None:
    if job.work_mode == WorkMode.REMOTE:
        return 1.0  # a remote job is anywhere
    if not candidate.locations:
        return None
    where = job.location.strip().lower()
    if not where:
        return None
    return 1.0 if any(place in where or where in place for place in candidate.locations) else 0.0


def _work_mode_fit(job: Job, candidate: Candidate) -> float | None:
    if candidate.work_mode is None:
        return None
    if job.work_mode == candidate.work_mode:
        return 1.0
    # Hybrid is a half step from either end.
    if WorkMode.HYBRID in (job.work_mode, candidate.work_mode):
        return 0.5
    return 0.0


def _salary_fit(job: Job, candidate: Candidate) -> float | None:
    """The ranges overlap. A missing end is open, as on the board's filter (ADR 0026)."""
    if job.salary_min is None and job.salary_max is None:
        return None
    if candidate.salary_min is None and candidate.salary_max is None:
        return None
    too_low = (
        job.salary_max is not None
        and candidate.salary_min is not None
        and job.salary_max < candidate.salary_min
    )
    too_high = (
        job.salary_min is not None
        and candidate.salary_max is not None
        and job.salary_min > candidate.salary_max
    )
    return 0.0 if too_low or too_high else 1.0


def match(job: Job, candidate: Candidate | None) -> Match | None:
    """How well `job` fits `candidate`, or None when there is nothing honest to say."""
    if candidate is None or not job.skills:
        return None
    matched = [skill for skill in job.skills if skill.lower() in candidate.skills]
    missing = [skill for skill in job.skills if skill.lower() not in candidate.skills]

    parts = [(SKILLS_WEIGHT, len(matched) / len(job.skills))]
    for weight, fit in (
        (LOCATION_WEIGHT, _location_fit(job, candidate)),
        (WORK_MODE_WEIGHT, _work_mode_fit(job, candidate)),
        (SALARY_WEIGHT, _salary_fit(job, candidate)),
    ):
        if fit is not None:
            parts.append((weight, fit))

    total = sum(weight for weight, _ in parts)
    earned = sum(weight * fit for weight, fit in parts)
    # +0.5 and truncate: plain round() would round 62.5 down to 62.
    return Match(int(100 * earned / total + 0.5), matched, missing)
