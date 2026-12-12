"""How good a CV built in the app is for a hiring system and the person behind it.

Unlike the rules for an uploaded PDF (profiles/ats.py), which only see text,
these read the CV's own fields, so they judge what is written and not just that a
heading is there: a one-line summary, a job with no dates or a bullet with no
result all cost points, and each tip says where. Fixed rules, no AI: the same CV
always gets the same score. The weights are our own judgement, not a standard.
"""

import re

from app.modules.profiles.ats import Check

from .schemas import CvData, Entry

_SUMMARY_WORDS = (30, 80)
_SKILLS_WANTED = 8
# A verb that says what was done. Past tense covers most ("Designed"); these are
# the irregular ones and the present tense used for a current job.
_VERBS = frozenset(
    [
        "built",
        "led",
        "ran",
        "wrote",
        "cut",
        "made",
        "set",
        "won",
        "drove",
        "grew",
        "taught",
        "sold",
        "took",
        "kept",
        "found",
        "held",
        "sped",
        "build",
        "lead",
        "run",
        "write",
        "make",
        "own",
        "design",
        "develop",
        "create",
        "manage",
        "maintain",
        "ship",
        "test",
        "automate",
        "analyse",
        "analyze",
        "improve",
        "reduce",
        "launch",
        "deploy",
        "mentor",
        "train",
        "support",
        "review",
        "plan",
    ]
)
# These start a line that describes a duty, not something done.
_WEAK = frozenset(
    ["worked", "helped", "assisted", "tried", "responsible", "involved", "participated", "was"]
)
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


def _short(text: str) -> str:
    """Enough of a line to recognise it in a tip."""
    words = text.split()
    return " ".join(words[:5]) + ("…" if len(words) > 5 else "")


def _mentions(text: str, skill: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(skill)}(?!\w)", text, re.IGNORECASE) is not None


def _summary(data: CvData) -> Check:
    text = data.summary.strip()
    if not text:
        return Check(
            "Summary", 0, 15, "Write 2 to 4 sentences about what you do and your strongest skills."
        )
    words = len(text.split())
    low, high = _SUMMARY_WORDS
    tips = []
    points = 0
    if low <= words <= high:
        points += 8
    else:
        points += 2
        tips.append(f"It has {words} words; aim for {low} to {high}.")
    if len([part for part in re.split(r"[.!?]+", text) if part.strip()]) >= 2:
        points += 3
    else:
        tips.append("Use at least two sentences.")
    named = sum(1 for skill in data.skills if _mentions(text, skill))
    if named >= 2:
        points += 4
    elif data.skills:
        tips.append(
            f"Name at least two of your skills in it, such as {', '.join(data.skills[:2])}."
        )
    else:
        tips.append("Add skills, then name the strongest ones here.")
    return Check("Summary", points, 15, " ".join(tips) or None)


def _work(data: CvData) -> list[Entry]:
    """Jobs and projects: where a CV shows what someone did."""
    return [entry for entry in [*data.experience, *data.projects] if entry.title]


def _experience(data: CvData) -> Check:
    entries = _work(data)
    if not entries:
        return Check("Experience", 0, 20, "Add a job, an internship or a project you built.")
    tips = []
    thin = [entry for entry in entries if len([b for b in entry.bullets if b.strip()]) < 2]
    points = round(10 * (len(entries) - len(thin)) / len(entries))
    if thin:
        tips.append(f"Give “{thin[0].title}” at least two bullet points.")
    jobs = [entry for entry in data.experience if entry.title]
    if not jobs:
        points += 5
        tips.append("Add work or internship experience when you have it, with its dates.")
    else:
        undated = [job for job in jobs if not (job.start and (job.end or job.current))]
        points += round(10 * (len(jobs) - len(undated)) / len(jobs))
        if undated:
            tips.append(f"Add the start and end month of “{undated[0].title}”.")
    return Check("Experience", points, 20, " ".join(tips) or None)


def _bullets(data: CvData) -> list[str]:
    return [bullet.strip() for entry in _work(data) for bullet in entry.bullets if bullet.strip()]


def _verbs(bullets: list[str]) -> Check:
    if not bullets:
        return Check("Strong verbs", 0, 10, "Start each bullet with what you did: Built, Led, Cut.")
    weak = []
    for bullet in bullets:
        first = re.sub(r"[^a-z]", "", bullet.split()[0].lower())
        if first in _WEAK or not (first in _VERBS or first.endswith("ed")):
            weak.append(bullet)
    points = round(10 * (len(bullets) - len(weak)) / len(bullets))
    tip = f"Start “{_short(weak[0])}” with what you did: Built, Led, Cut." if weak else None
    return Check("Strong verbs", points, 10, tip)


def _results(bullets: list[str]) -> Check:
    if not bullets:
        return Check("Measurable results", 0, 20, "Show results in numbers: users, time, money.")
    without = [bullet for bullet in bullets if not re.search(r"\d", _YEAR.sub("", bullet))]
    # Half of the bullets, and at least three, with a number is what full marks need.
    wanted = max(3, (len(bullets) + 1) // 2)
    have = len(bullets) - len(without)
    points = round(20 * min(1, have / wanted))
    tip = None
    if points < 20:
        tip = f"{have} of {wanted} needed have a number. "
        tip += (
            f"How many, how fast or how much for “{_short(without[0])}”?"
            if without
            else "Add more bullets with results."
        )
    return Check("Measurable results", points, 20, tip)


def _skills(data: CvData) -> Check:
    count = len([skill for skill in data.skills if skill.strip()])
    points = 10 if count >= _SKILLS_WANTED else 6 if count >= 5 else 3 if count else 0
    tip = f"You list {count}; aim for {_SKILLS_WANTED} or more that you can talk about."
    return Check("Skills", points, 10, None if points == 10 else tip)


def _education(data: CvData) -> Check:
    entries = [entry for entry in data.education if entry.title]
    if not entries:
        return Check("Education", 0, 5, "Add your degree and the year you finish it.")
    if not any(entry.end or entry.current for entry in entries):
        return Check("Education", 3, 5, f"Add the year of “{entries[0].title}”.")
    return Check("Education", 5, 5, None)


def _contact(data: CvData) -> Check:
    basics = data.basics
    links = " ".join(basics.links).lower()
    parts = [
        ("an email address", 3, bool(basics.email)),
        ("a phone number", 3, bool(basics.phone)),
        ("your LinkedIn link", 2, "linkedin." in links),
        (
            "a GitHub or portfolio link",
            2,
            any("linkedin." not in link.lower() for link in basics.links),
        ),
    ]
    missing = [name for name, _, found in parts if not found]
    tip = f"Add {', '.join(missing)}." if missing else None
    return Check("Contact details", sum(p for _, p, found in parts if found), 10, tip)


def _length(words: int) -> Check:
    if 250 <= words <= 900:
        return Check("Length", 10, 10, None)
    points = 5 if 150 <= words <= 1300 else 0
    advice = "Add more detail about your work" if words < 250 else "Cut it down"
    return Check("Length", points, 10, f"{advice}: it has {words} words, aim for 250 to 900.")


def checks(data: CvData, words: int) -> list[Check]:
    """Every rule for this CV; `words` is how many the printed PDF has. The
    points of all rules together are at most 100."""
    bullets = _bullets(data)
    return [
        _summary(data),
        _experience(data),
        _verbs(bullets),
        _results(bullets),
        _skills(data),
        _education(data),
        _contact(data),
        _length(words),
    ]
