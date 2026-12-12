"""How readable a CV is to an applicant-tracking system (Module 10.1).

Worked out from the CV's text by fixed rules, so the same CV always gets the
same score and every point can be explained. The AI writes the feedback; it
never sets the score (as with the job match, ADR 0029).

These rules are our own judgement of what such systems read well, not a
published standard.
"""

import re
from dataclasses import dataclass

from app.core.redaction import has_email, has_phone


@dataclass(frozen=True)
class Check:
    """One rule: what it earned, and what to do if that isn't everything."""

    label: str
    points: int
    max_points: int
    tip: str | None


# Each is worth 10. Projects stand in for experience on a student's CV.
_SECTIONS = {
    "Summary": r"summary|profile|objective|about me",
    "Experience": r"experience|employment|work history|internships?|projects",
    "Education": r"education|academics?|qualifications?",
    "Skills": r"skills|technologies|competencies|expertise",
}
_SECTION_POINTS = 10
# A heading is a short line, not a sentence that happens to use the word.
_HEADING_WORDS = 4

_RESULT = re.compile(
    r"\d\s*%"
    r"|(?:\brs\.?|\bpkr|\busd|\$)\s?\d"
    r"|\b\d+(?:\.\d+)?[xk]\b"
    r"|\b\d[\d,]*\+?\s+(?:users|customers|clients|students|members|people|projects|"
    r"requests|downloads|apps|websites|hours|days|weeks|seconds|developers|engineers|"
    r"records|pages|apis)\b",
    re.IGNORECASE,
)
_BULLET = re.compile("^\\s*[\u2022\u2023\u25aa\u25a0\u25cf\u25e6\u00b7\uf0b7*\u2013-]\\s*\\S")


def _sections(lines: list[str]) -> list[Check]:
    headings = [
        line for line in lines if len(line.split()) <= _HEADING_WORDS and not line.endswith(".")
    ]
    checks = []
    for name, words in _SECTIONS.items():
        found = any(re.search(rf"\b(?:{words})\b", line, re.IGNORECASE) for line in headings)
        checks.append(
            Check(
                f"{name} section",
                _SECTION_POINTS if found else 0,
                _SECTION_POINTS,
                None if found else f'Add a section with a clear "{name}" heading.',
            )
        )
    return checks


def _results(lines: list[str]) -> Check:
    count = sum(1 for line in lines if _RESULT.search(line))
    points = (0, 7, 14, 20)[min(count, 3)]
    tip = 'Show results as numbers, for example "cut load time by 40%". Aim for three.'
    return Check("Measurable results", points, 20, None if points == 20 else tip)


def _bullets(lines: list[str]) -> Check:
    count = sum(1 for line in lines if _BULLET.match(line))
    points = 15 if count >= 5 else 8 if count >= 2 else 0
    tip = "Write your work as short bullet points, using a plain \u2022 mark."
    return Check("Bullet points", points, 15, None if points == 15 else tip)


def _length(text: str) -> Check:
    words = len(text.split())
    if 250 <= words <= 900:
        return Check("Length", 15, 15, None)
    points = 8 if 150 <= words <= 1300 else 0
    advice = "Add more detail about your work" if words < 250 else "Cut it down"
    return Check("Length", points, 15, f"{advice}: it has {words} words, aim for 250 to 900.")


def _contact(text: str) -> Check:
    missing = [
        what
        for what, found in (
            ("an email address", has_email(text)),
            ("a phone number", has_phone(text)),
        )
        if not found
    ]
    tip = f"Add {' and '.join(missing)}." if missing else None
    return Check("Contact details", 10 - 5 * len(missing), 10, tip)


def checks(text: str) -> list[Check]:
    """Every rule for this CV text, unredacted: contact details count. The
    points of all rules together are at most 100."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return [*_sections(lines), _results(lines), _bullets(lines), _length(text), _contact(text)]
