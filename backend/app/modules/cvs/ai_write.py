""" "Write with AI": one pass over the whole CV - a summary and better bullets,
plus questions where only the person knows the answer (ADR 0030, ADR 0027).

Models like to invent numbers, and an invented result on a CV is a lie with the
candidate's name on it. So everything that comes back is checked here by plain
rules: a number that is not in the CV or in the person's own answers, a leftover
placeholder, or bullets that do not line up with the originals are thrown away.
"""

import re
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.modules.ai.models import AiTaskKind
from app.modules.ai.service import AiTask

from .schemas import (
    MAX_BULLETS,
    CvBuildResult,
    CvData,
    CvWriteEntry,
    CvWriteResult,
    Entry,
    WriteAnswer,
)

# A CV can be large; a prompt needs far less.
_ENTRIES = 6
_MAX_QUESTIONS = 3
_SECTIONS = ("experience", "projects")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_PLACEHOLDER = re.compile(r"\[[a-z ]+\]", re.IGNORECASE)

_Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class _Entry(BaseModel):
    id: str
    bullets: list[_Line] = []


class WriteDraft(BaseModel):
    """The model's answer, before it is checked."""

    summary: _Line = ""
    entries: list[_Entry] = []
    questions: list[_Line] = []


TASK = AiTask(
    kind=AiTaskKind.CV_WRITE,
    instructions=(
        "You write a CV for a job seeker from the facts they gave: headline, skills, "
        "experience, projects, education and their answers to earlier questions. "
        "Write plainly and truthfully, the way a good recruiter would want to read it. "
        "(1) summary: exactly three sentences, 45 to 70 words in all. Sentence 1 says who "
        "they are, their stage and the two or three skills their work shows. Sentence 2 "
        "starts with a past-tense verb and gives one or two concrete things they have "
        "done, with numbers if the facts give them. Sentence 3 starts with 'Looking for' "
        "and names the kind of role. No 'I', no 'you'. Never rate or praise them: no "
        "'strong', 'expert', 'proficient', 'robust', 'demonstrated ability', 'track "
        "record', 'passionate', 'hardworking', 'team player' or 'results-driven'. "
        "(2) entries: for each entry, by its id, its bullets one for one in the same "
        "order, each one line under 180 characters that starts with a past-tense verb "
        "and says what was done and the result if the facts give it. Name a tool in a "
        "bullet only if that same entry names it. If a bullet is already good, return "
        "it unchanged; never make it vaguer or longer for the sake of it. Every answer "
        "must appear, with its number, in a bullet of the entry its question is about; "
        "add a bullet for it if none fits. Work the answer into the sentence about the work "
        "itself ('Built an endpoint used by 30 staff'), never as 'Reported that...'. "
        "(3) questions: up to three short questions, each asking for one fact that is "
        "missing and would make an entry stronger, such as how many people used it or "
        "how much time it saved. Call the entry by its title, never by its id. Do not "
        "ask for anything the facts or the answers already say. "
        "Never invent a number, employer, tool, date, duty or result. "
        'Reply as JSON: {"summary": "...", "entries": [{"id": "experience-0", '
        '"bullets": ["..."]}], "questions": ["..."]}.'
    ),
    output=WriteDraft,
)


def _entries(data: CvData) -> list[tuple[str, str, int, object]]:
    """(id, section, position, entry) for the jobs and projects worth writing."""
    found = []
    for section in _SECTIONS:
        for index, entry in enumerate(getattr(data, section)[:_ENTRIES]):
            if entry.title:
                found.append((f"{section}-{index}", section, index, entry))
    return found


def facts(data: CvData, answers: list[WriteAnswer]) -> dict:
    """What the model is told: the CV's content, never the name or contact details."""
    return {
        "headline": data.basics.headline,
        "current_summary": data.summary,
        "skills": data.skills,
        "education": [
            {"title": e.title, "organisation": e.organisation, "ends": e.end or ""}
            for e in data.education[:_ENTRIES]
        ],
        "entries": [
            {
                "id": key,
                "kind": section,
                "title": entry.title,
                "organisation": entry.organisation,
                "current": entry.current,
                "bullets": entry.bullets,
            }
            for key, section, _, entry in _entries(data)
        ],
        "answers": [{"question": a.question, "answer": a.answer} for a in answers],
    }


def _numbers(text: str) -> set[str]:
    return {match.replace(",", "") for match in _NUMBER.findall(text)}


def _honest(line: str, known: set[str]) -> bool:
    return bool(line) and not _PLACEHOLDER.search(line) and _numbers(line) <= known


def _names(text: str, skill: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(skill)}(?!\w)", text, re.IGNORECASE) is not None


def _new_tools(data: CvData, entry, lines: list[str], answers: list[WriteAnswer]) -> bool:
    """Does a line claim one of their skills for work that never mentioned it?"""
    stated = " ".join(
        [entry.title, entry.organisation, *entry.bullets]
        + [f"{a.question} {a.answer}" for a in answers]
    )
    written = " ".join(lines)
    return any(_names(written, skill) and not _names(stated, skill) for skill in data.skills)


def _questions(data: CvData, asked: list[str]) -> list[str]:
    """The model's questions, with any internal entry id turned into its title."""
    titles = {key: entry.title for key, _, _, entry in _entries(data)}
    cleaned = []
    for question in asked:
        for key, title in titles.items():
            question = question.replace(key, title)
        if question and len(question) <= 300:
            cleaned.append(question)
    return cleaned[:_MAX_QUESTIONS]


def check(data: CvData, answers: list[WriteAnswer], draft: WriteDraft, told: str) -> CvWriteResult:
    """Keep only what can be trusted. `told` is all the text the model was given."""
    known = _numbers(told)
    drafted = {entry.id: [b for b in entry.bullets if b] for entry in draft.entries}
    entries = []
    for key, section, index, entry in _entries(data):
        before, after = list(entry.bullets), drafted.get(key)
        if not after or after == before:
            continue
        # One for one; with answers there may be up to two new ones.
        most = len(before) + (2 if answers else 0)
        if not len(before) <= len(after) <= min(most, MAX_BULLETS):
            continue
        if not all(len(line) <= 300 and _honest(line, known) for line in after):
            continue
        if _new_tools(data, entry, after, answers):
            continue
        entries.append(
            CvWriteEntry(
                section=section, index=index, title=entry.title, before=before, after=after
            )
        )
    summary = draft.summary if _honest(draft.summary, known) else None
    return CvWriteResult(
        summary=summary if summary != data.summary else None,
        entries=entries,
        questions=_questions(data, draft.questions),
    )


# --- from a few lines about yourself --------------------------------------------

_Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


class _Built(BaseModel):
    title: _Short = ""
    organisation: _Short = ""
    start: _Short | None = None
    end: _Short | None = None
    current: bool = False
    bullets: list[_Line] = []


class BuildDraft(BaseModel):
    summary: _Line = ""
    experience: list[_Built] = []
    projects: list[_Built] = []
    skills: list[_Short] = []


BUILD_TASK = AiTask(
    kind=AiTaskKind.CV_BUILD,
    instructions=(
        "A job seeker describes what they have done in their own words, in any style "
        "or language mix. Turn it into CV content in English. experience: one item per "
        "job or internship, with a short title, the organisation as they named it, "
        "start and end as YYYY-MM only if they gave the time, current true if they "
        "still do it, and one bullet per thing they said they did there, about that job only; one bullet is fine.  projects: one item per "
        "thing they built on their own or for study ('also built', 'bhi banaya'), "
        "never folded into a job, "
        "with a name, the tools used in organisation, and bullets for what they said about it. Each bullet "
        "is one line under 180 characters starting with a past-tense verb, saying "
        "what was done, with what, and the result if they gave it. skills: every tool "
        "and skill named anywhere in their notes (frameworks and databases too), then "
        "those already listed. summary: three sentences, 45 to 70 words, saying who "
        "they are, what they have done, and what role they are looking for; no 'I', no "
        "praise words. Use only what they wrote and the facts given: never invent an "
        "employer, project, tool, number, date or result. Leave out what you do not "
        "know. "
        'Reply as JSON: {"summary": "...", "experience": [{"title": "...", '
        '"organisation": "...", "start": null, "end": null, "current": false, '
        '"bullets": ["..."]}], "projects": [{"title": "...", "organisation": "tool, tool", "bullets": ["..."]}], "skills": ["..."]}.'
    ),
    output=BuildDraft,
)

_MONTH = re.compile(r"^(\d{4})(-(0[1-9]|1[0-2]))?$")


def _said(text: str, told: str) -> bool:
    return bool(text) and text.lower() in told.lower()


def _when(value: str | None, told: str) -> str | None:
    """A month only when the year was really given."""
    found = _MONTH.match(value or "")
    return value if found and found.group(1) in told else None


def _built(item: _Built, told: str, known: set[str], is_project: bool) -> Entry | None:
    bullets = [b for b in item.bullets if len(b) <= 300 and _honest(b, known)][:MAX_BULLETS]
    # A company they never named is not put on their CV; a project's tools are
    # only the ones they mentioned.
    if is_project:
        tools = [t.strip() for t in item.organisation.split(",")]
        organisation = ", ".join(t for t in tools if _said(t, told))
    else:
        organisation = item.organisation if _said(item.organisation, told) else ""
    title = item.title[:150] if _honest(item.title, known) else ""
    if not title or not (bullets or organisation):
        return None
    start, end = _when(item.start, told), _when(item.end, told)
    return Entry(
        title=title,
        organisation=organisation[:200],
        start=start,
        end=None if item.current else end,
        current=item.current,
        bullets=bullets,
    )


def check_build(draft: BuildDraft, told: str) -> CvBuildResult:
    """Keep only what `told` (everything the model was given) supports."""
    known = _numbers(told)
    experience = [_built(item, told, known, False) for item in draft.experience[:_ENTRIES]]
    projects = [_built(item, told, known, True) for item in draft.projects[:_ENTRIES]]
    return CvBuildResult(
        summary=draft.summary if _honest(draft.summary, known) else None,
        experience=[e for e in experience if e],
        projects=[p for p in projects if p],
        skills=list(dict.fromkeys(s for s in draft.skills if len(s) <= 40 and _said(s, told)))[:30],
    )
