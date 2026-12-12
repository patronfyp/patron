"""How long someone has worked, from the dates on their CV (Module 10.2).

Only the experience section counts, and only entries with a start date; with
none the answer is None, not 0, because a CV with no dates says nothing about
how long (ADR 0029: no score part is better than a made-up one).
"""

from datetime import date

from .schemas import CvData


def _month_number(value: str, *, end: bool) -> int:
    """ "2024-03" is March; a bare "2024" is the whole year, so January as a
    start and December as an end."""
    year, _, month = value.partition("-")
    return int(year) * 12 + (int(month) - 1 if month else 11 if end else 0)


def years_of_experience(data: CvData, today: date) -> float | None:
    """Months worked, in years. Overlapping jobs are counted once."""
    now = today.year * 12 + today.month - 1
    spans = []
    for entry in data.experience:
        if entry.start is None:
            continue
        start = _month_number(entry.start, end=False)
        finish = now if entry.current or entry.end is None else _month_number(entry.end, end=True)
        # An end before the start is a typo, not negative time.
        spans.append((start, min(max(finish, start), now)))
    if not spans:
        return None

    months = 0
    reached = -1
    for start, finish in sorted(spans):
        start = max(start, reached)
        if finish > start:
            months += finish - start
            reached = finish
    return months / 12
