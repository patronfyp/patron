"""What a job pays. Two answers side by side: the AI's estimate of the market
for that role and city (its own knowledge, not live data, so it is labelled so
and checked for sense), and the range of our own open jobs like it."""

from pydantic import BaseModel

from app.modules.ai.models import AiTaskKind
from app.modules.ai.service import AiTask

from .matching import canonical, title_overlap
from .schemas import MarketSalary, SalaryGuide

# Fewer jobs than this is a guess, not a range.
ENOUGH = 3
_SIMILAR_TITLE = 0.5


def _alike(job_title: str, job_skills: list[str], title: str, skills: set[str]) -> bool:
    overlap = title_overlap(job_title, [title]) if title else None
    if overlap is not None and overlap >= _SIMILAR_TITLE:
        return True
    shared = skills & {canonical(skill) for skill in job_skills}
    return len(shared) >= min(2, len(skills)) if skills else False


def _at(values: list[int], share: float) -> int:
    ordered = sorted(values)
    return ordered[round(share * (len(ordered) - 1))]


def guide(rows: list[tuple], *, title: str, level: str | None, skills: list[str]) -> SalaryGuide:
    """`rows` are (title, level, skills, min, max). The range runs from the lower
    quarter of the minimums to the upper quarter of the maximums."""
    wanted = {canonical(skill) for skill in skills if skill.strip()}
    similar = [row for row in rows if _alike(row[0], row[2] or [], title, wanted)]
    at_level = [row for row in similar if level and row[1] == level]
    same_level = len(at_level) >= ENOUGH
    chosen = at_level if same_level else similar
    if len(chosen) < ENOUGH:
        return SalaryGuide(count=len(chosen), low=None, high=None, same_level=False)
    lows = [row[3] if row[3] is not None else row[4] for row in chosen]
    highs = [row[4] if row[4] is not None else row[3] for row in chosen]
    return SalaryGuide(
        count=len(chosen), low=_at(lows, 0.25), high=_at(highs, 0.75), same_level=same_level
    )


class MarketDraft(BaseModel):
    """The model's answer, before it is checked."""

    min: int
    max: int
    note: str = ""


TASK = AiTask(
    kind=AiTaskKind.SALARY_ESTIMATE,
    instructions=(
        "You estimate what employers in Pakistan currently pay for one job: the gross "
        "monthly salary in Pakistani rupees, as a realistic minimum and maximum. Weigh "
        "the city (Karachi, Lahore and Islamabad usually pay more than smaller cities), "
        "the level, the job type (internships and part-time pay much less) and the "
        "skills. Assume a local employer unless the data says otherwise. Do not give "
        "international or US-dollar market rates. "
        "Give what most local employers actually pay, the middle of the market, not "
        "what the best-paying companies or remote foreign employers offer; for interns "
        "and juniors stay conservative. "
        'Reply as JSON: {"min": 120000, "max": 180000, "note": "one sentence under 160 '
        'characters on what moves the figure within this range"}.'
    ),
    output=MarketDraft,
)

# Monthly PKR. Anything outside is not a salary someone should be shown.
_LOWEST, _HIGHEST = 10_000, 3_000_000
_WIDEST = 3.5
_STEP = 5_000


def checked(draft: MarketDraft) -> MarketSalary | None:
    """The estimate, rounded, or None when it makes no sense."""
    low, high = draft.min, draft.max
    if not _LOWEST <= low <= high <= _HIGHEST or high > low * _WIDEST:
        return None
    return MarketSalary(
        low=round(low / _STEP) * _STEP,
        high=round(high / _STEP) * _STEP,
        note=draft.note.strip()[:200],
    )
