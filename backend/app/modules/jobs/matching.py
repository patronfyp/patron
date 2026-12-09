"""How well a job fits a candidate (Module 10.2, ADR 0029).

Worked out from fields both sides already have: no AI and no extra queries, so
every job card can carry it. The AI only explains a score afterwards.

The skills the job lists are what counts most. The job's title against theirs,
the job's level against their years of experience, location, work mode and
salary add to it when both sides have said something about them; a part with no
data on either side is left out, never guessed. There is no score at all when
the candidate has no skills or the job lists none, because the rest alone would
say little.

Skills are compared by a plain form, so "JS" and "JavaScript", or "Node" and
"Node.js", are the same skill. Titles are compared by the words that matter
in them. Both lists below are ours, and short: add to them as real profiles
show what is missing.
"""

import re
from dataclasses import dataclass

from app.modules.profiles.models import Profile, WorkMode

from .models import Job, JobLevel

SKILLS_WEIGHT = 60
LOCATION_WEIGHT = 15
WORK_MODE_WEIGHT = 15
SALARY_WEIGHT = 10
TITLE_WEIGHT = 15
EXPERIENCE_WEIGHT = 10

# Spellings that mean the same skill, after `canonical` has squashed them.
_SKILL_ALIASES = {
    "js": "javascript",
    "ecmascript": "javascript",
    "ts": "typescript",
    "reactjs": "react",
    "node": "nodejs",
    "expressjs": "express",
    "vuejs": "vue",
    "postgres": "postgresql",
    "mongo": "mongodb",
    "k8s": "kubernetes",
    "ml": "machinelearning",
    "dl": "deeplearning",
    "ai": "artificialintelligence",
    "nlp": "naturallanguageprocessing",
    "golang": "go",
    "gcp": "googlecloud",
    "googlecloudplatform": "googlecloud",
    "amazonwebservices": "aws",
    "html5": "html",
    "css3": "css",
    "tailwindcss": "tailwind",
    "restful": "restapi",
    "restfulapi": "restapi",
    "restapis": "restapi",
    "restfulapis": "restapi",
    "rest": "restapi",
    "sklearn": "scikitlearn",
    "mssql": "sqlserver",
    "microsoftsqlserver": "sqlserver",
    "dotnet": "net",
    "csharp": "c#",
    "cpp": "c++",
    "cicd": "cicd",
    "oop": "objectorientedprogramming",
    "springboot": "spring",
    "msexcel": "excel",
    "microsoftexcel": "excel",
}


def canonical(skill: str) -> str:
    """A skill's plain form: no case, spaces or punctuation (but C++ and C#
    keep theirs), with the common short names spelled out."""
    squashed = re.sub(r"[^a-z0-9+#]", "", skill.lower())
    return _SKILL_ALIASES.get(squashed, squashed)


# Words in a title that say how senior or what kind of contract, not what the
# job is. Level has its own part.
_TITLE_NOISE = frozenset(
    [
        "senior",
        "sr",
        "junior",
        "jr",
        "lead",
        "intern",
        "internship",
        "trainee",
        "associate",
        "principal",
        "staff",
        "head",
        "i",
        "ii",
        "iii",
        "the",
        "of",
        "and",
        "a",
        "an",
        "for",
        "at",
        "in",
        "to",
        "with",
        "remote",
        "hybrid",
        "onsite",
        "full",
        "time",
        "part",
        "contract",
    ]
)
_ROLE_WORDS = {
    "engineer": "developer",
    "programmer": "developer",
    "dev": "developer",
    "swe": "developer",
    "coder": "developer",
}
_TITLE_PHRASES = (
    (re.compile(r"front[\s-]*end"), "frontend"),
    (re.compile(r"back[\s-]*end"), "backend"),
    (re.compile(r"full[\s-]*stack"), "fullstack"),
    (re.compile(r"ui\s*/\s*ux"), "uiux"),
)


def _title_words(title: str) -> frozenset[str]:
    """The words that say what the job is: "Senior Back-end Engineer" is
    {backend, developer}."""
    text = (title or "").lower()
    for pattern, replacement in _TITLE_PHRASES:
        text = pattern.sub(replacement, text)
    words = set()
    for token in re.findall(r"[a-z0-9+#.]+", text):
        token = token.strip(".")
        if not token or token in _TITLE_NOISE:
            continue
        token = _ROLE_WORDS.get(canonical(token), canonical(token))
        # Plurals, so "analytics" and "analytic" agree; both sides get the same.
        if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        words.add(token)
    return frozenset(words)


# Years of experience a level asks for: (least, most). Over the top is a
# smaller problem than under the bottom.
_LEVEL_YEARS = {
    JobLevel.INTERN: (0, 1),
    JobLevel.JUNIOR: (0, 2),
    JobLevel.MID: (2, 5),
    JobLevel.SENIOR: (5, 10),
    JobLevel.LEAD: (7, 99),
}


@dataclass(frozen=True)
class Candidate:
    """What the score needs from a profile. Skills and places are lowercased."""

    skills: frozenset[str]
    work_mode: str | None
    locations: tuple[str, ...]
    salary_min: int | None
    salary_max: int | None
    headline: str | None
    # What they call themselves: job title, headline.
    titles: tuple[str, ...] = ()
    # From the dates on their CV; None when there is no CV or it has no dates.
    years_experience: float | None = None


@dataclass(frozen=True)
class Match:
    """A score from 0 to 100, and the skills behind it (the job's own spelling)."""

    score: int
    matched_skills: list[str]
    missing_skills: list[str]


def _titles(profile: Profile | None) -> tuple[str, ...]:
    if profile is None:
        return ()
    return tuple(title for title in (profile.job_title, profile.headline) if title)


def candidate_from(
    profile: Profile | None, years_experience: float | None = None
) -> Candidate | None:
    """The candidate to score, or None if there is no profile or no skills.
    `years_experience` comes from their CV, which the profile has no dates for."""
    if profile is None or not profile.skills:
        return None
    # Where they'd like to work; their city only if they named no place.
    places = profile.preferred_locations or ([profile.city] if profile.city else [])
    return Candidate(
        skills=frozenset(canonical(skill) for skill in profile.skills),
        work_mode=profile.work_mode,
        locations=tuple(place.strip().lower() for place in places if place.strip()),
        salary_min=profile.salary_min,
        salary_max=profile.salary_max,
        headline=profile.headline,
        titles=_titles(profile),
        years_experience=years_experience,
    )


def candidate_with_skills(
    profile: Profile | None, skills: list[str], years_experience: float | None = None
) -> Candidate | None:
    """The candidate as a CV describes them: the CV's skills, with the profile's
    preferences (#171). None if the CV lists no skills."""
    if not skills:
        return None
    places = []
    if profile is not None:
        places = profile.preferred_locations or ([profile.city] if profile.city else [])
    return Candidate(
        skills=frozenset(canonical(skill) for skill in skills),
        work_mode=profile.work_mode if profile else None,
        locations=tuple(place.strip().lower() for place in places if place.strip()),
        salary_min=profile.salary_min if profile else None,
        salary_max=profile.salary_max if profile else None,
        headline=profile.headline if profile else None,
        titles=_titles(profile),
        years_experience=years_experience,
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


def title_overlap(job_title: str, titles: tuple[str, ...] | list[str]) -> float | None:
    """The share of the job title's words found in the best of `titles`, or
    None when either side has no words to compare."""
    wanted = _title_words(job_title)
    if not wanted or not titles:
        return None
    return max(len(wanted & _title_words(title)) / len(wanted) for title in titles)


def _title_fit(job: Job, candidate: Candidate) -> float | None:
    return title_overlap(job.title, candidate.titles)


def _experience_fit(job: Job, candidate: Candidate) -> float | None:
    """Their years against what the job's level asks: inside it is a full fit,
    within a year under (or two over) is half, further is none."""
    if candidate.years_experience is None or job.level not in _LEVEL_YEARS:
        return None
    least, most = _LEVEL_YEARS[JobLevel(job.level)]
    years = candidate.years_experience
    gap = least - years if years < least else max(years - most, 0) / 2
    return 1.0 if gap <= 0 else 0.5 if gap <= 1 else 0.0


def match(job: Job, candidate: Candidate | None) -> Match | None:
    """How well `job` fits `candidate`, or None when there is nothing honest to say."""
    if candidate is None or not job.skills:
        return None
    matched = [skill for skill in job.skills if canonical(skill) in candidate.skills]
    missing = [skill for skill in job.skills if canonical(skill) not in candidate.skills]

    parts = [(SKILLS_WEIGHT, len(matched) / len(job.skills))]
    for weight, fit in (
        (TITLE_WEIGHT, _title_fit(job, candidate)),
        (EXPERIENCE_WEIGHT, _experience_fit(job, candidate)),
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
