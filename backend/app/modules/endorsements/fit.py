"""How well someone could recommend a candidate for a job (Module 10.8).

Plain arithmetic, like the job match (ADR 0029): the same answer every time, no
AI, and every point can be named. Someone is a good person to ask when they
know the candidate (a verified employer or university in common), and know
the work the job is about (the job's skills on their profile, a similar job
title). A part with no data on either side is left out; knowing the candidate
always counts, since "nothing verified in common" is an answer too.

The weights are our own judgement, not a standard.
"""

from dataclasses import dataclass

from app.modules.jobs.matching import canonical, title_overlap
from app.modules.verification.models import VerificationKind

SKILLS_WEIGHT = 40
TITLE_WEIGHT = 20
EMPLOYER_WEIGHT = 25
UNIVERSITY_WEIGHT = 15

# The first reasons worth showing, and how many of the job's skills to name.
_SKILLS_NAMED = 3
# A title that shares this much of the job title's wording counts as the same field.
_SAME_FIELD = 0.5


@dataclass(frozen=True)
class Fit:
    """A score from 0 to 100 and the reasons behind it, in plain words."""

    score: int
    reasons: list[str]


def fit(
    *,
    job_title: str,
    job_skills: list[str],
    skills: list[str],
    title: str | None,
    shared: set[VerificationKind],
) -> Fit:
    """`skills` and `title` are the possible recommender's; `shared` is what
    they and the candidate have verified in common."""
    reasons: list[str] = []
    parts: list[tuple[int, float]] = []

    have = {canonical(skill) for skill in skills}
    if job_skills and have:
        matched = [skill for skill in job_skills if canonical(skill) in have]
        parts.append((SKILLS_WEIGHT, len(matched) / len(job_skills)))
        if matched:
            named = ", ".join(matched[:_SKILLS_NAMED])
            reasons.append(f"Lists {len(matched)} of the job's skills: {named}")

    overlap = title_overlap(job_title, [title] if title else [])
    if overlap is not None:
        parts.append((TITLE_WEIGHT, overlap))
        if overlap >= _SAME_FIELD:
            reasons.append(f"Works as {title}")

    employer = VerificationKind.EMPLOYER in shared
    university = VerificationKind.UNIVERSITY in shared
    parts.append((EMPLOYER_WEIGHT, 1.0 if employer else 0.0))
    parts.append((UNIVERSITY_WEIGHT, 1.0 if university else 0.0))
    if employer:
        reasons.append("Verified at the same employer as you")
    if university:
        reasons.append("Verified at the same university as you")

    total = sum(weight for weight, _ in parts)
    earned = sum(weight * share for weight, share in parts)
    # +0.5 and truncate: plain round() would round 62.5 down to 62.
    return Fit(int(100 * earned / total + 0.5), reasons)
