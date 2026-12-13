"""Database queries for jobs - no business decisions here."""

import uuid
from datetime import datetime

from sqlalchemy import ColumnElement, Select, and_, func, or_, select, union
from sqlalchemy import delete as sql_delete
from sqlalchemy.dialects.postgresql import array, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.companies.models import Company

from .models import Job, JobStatus, SavedJob
from .schemas import JobSearch


def status_filter(status: str, now: datetime) -> ColumnElement[bool]:
    """The SQL for a displayed status: "expired" is an open job past its date,
    and "open" excludes those."""
    if status == "expired":
        return and_(Job.status == JobStatus.OPEN, Job.expires_at <= now)
    if status == JobStatus.OPEN:
        return and_(
            Job.status == JobStatus.OPEN, or_(Job.expires_at.is_(None), Job.expires_at > now)
        )
    return Job.status == status


async def list_for_company(
    session: AsyncSession,
    company_id: uuid.UUID,
    *,
    status: str | None,
    now: datetime,
    limit: int,
    offset: int,
) -> tuple[list[Job], int]:
    """One page of the company's jobs, newest first, and the total that match."""
    where = [Job.company_id == company_id]
    if status is not None:
        where.append(status_filter(status, now))
    total = await session.scalar(select(func.count()).select_from(Job).where(*where))
    rows = await session.scalars(
        select(Job)
        .where(*where)
        .order_by(Job.created_at.desc(), Job.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def count_for_company(
    session: AsyncSession, company_id: uuid.UUID, *, status: str, now: datetime
) -> int:
    """How many of the company's jobs have this displayed status. Uses
    `ix_jobs_company_id_status`."""
    return (
        await session.scalar(
            select(func.count())
            .select_from(Job)
            .where(Job.company_id == company_id, status_filter(status, now))
        )
        or 0
    )


def _same_words(column: ColumnElement[str], text: str) -> ColumnElement[bool]:
    """`column` equals `text` ignoring capitals and extra spaces."""
    squeezed = func.regexp_replace(func.btrim(column), r"\s+", " ", "g")
    return func.lower(squeezed) == " ".join(text.lower().split())


async def find_duplicate(
    session: AsyncSession,
    company_id: uuid.UUID,
    *,
    title: str,
    location: str,
    exclude_id: uuid.UUID | None = None,
) -> Job | None:
    """A draft or open job of this company with the same title and location,
    ignoring capitals and extra spaces. A closed job is not a duplicate."""
    where = [
        Job.company_id == company_id,
        Job.status.in_([JobStatus.DRAFT, JobStatus.OPEN]),
        _same_words(Job.title, title),
        _same_words(Job.location, location),
    ]
    if exclude_id is not None:
        where.append(Job.id != exclude_id)
    return await session.scalar(select(Job).where(*where).limit(1))


async def get_by_id(session: AsyncSession, job_id: uuid.UUID) -> Job | None:
    """Whichever company's it is. The caller decides who may see it."""
    return await session.get(Job, job_id)


async def get(session: AsyncSession, company_id: uuid.UUID, job_id: uuid.UUID) -> Job | None:
    return await session.scalar(select(Job).where(Job.company_id == company_id, Job.id == job_id))


async def add(session: AsyncSession, job: Job) -> Job:
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return job


async def save(session: AsyncSession, job: Job) -> Job:
    await session.commit()
    await session.refresh(job)
    return job


async def delete(session: AsyncSession, job: Job) -> None:
    await session.delete(job)
    await session.commit()


# --- The jobs board (#130, ADR 0026) ---

# One row per job: the job, its company, and whether `me` saved it - one query
# for a whole page, however many companies are on it.
BoardRow = tuple[Job, Company, bool]


def _contains(query: str) -> str:
    """An ILIKE pattern for "contains `query`", with its own % and _ escaped."""
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _matching_text(query: str) -> Select:
    """Ids of jobs whose title, company name or a skill matches `query`.

    Each part is its own indexed lookup (trigram on title and company name,
    GIN on the lowercased skills) and the ids are combined with UNION: an OR
    across the jobs-companies join would make Postgres scan instead.
    """
    pattern = _contains(query)
    by_title = select(Job.id).where(Job.title.ilike(pattern, escape="\\"))
    by_company = (
        select(Job.id)
        .join(Company, Company.id == Job.company_id)
        .where(Company.name.ilike(pattern, escape="\\"))
    )
    by_skill = select(Job.id).where(Job.skill_keys.contains(array([query.lower()])))
    return union(by_title, by_company, by_skill)


def _board_filters(search: JobSearch, now: datetime) -> list[ColumnElement[bool]]:
    """Open, unexpired jobs that match every filter sent."""
    where = [status_filter(JobStatus.OPEN, now)]
    if search.q:
        where.append(Job.id.in_(_matching_text(search.q)))
    if search.company_id:
        # Served by ix_jobs_company_id_status.
        where.append(Job.company_id == search.company_id)
    if search.location:
        where.append(Job.location.ilike(_contains(search.location), escape="\\"))
    if search.work_modes:
        where.append(Job.work_mode.in_(search.work_modes))
    if search.job_types:
        where.append(Job.job_type.in_(search.job_types))
    if search.levels:
        where.append(Job.level.in_(search.levels))
    if search.skills:
        where.append(Job.skill_keys.overlap(array(search.skills)))
    if search.salary_min is not None or search.salary_max is not None:
        # Ranges overlap; a job with no salary at all never matches. A job
        # with only one end is open on the other.
        where.append(or_(Job.salary_min.is_not(None), Job.salary_max.is_not(None)))
        if search.salary_min is not None:
            where.append(or_(Job.salary_max.is_(None), Job.salary_max >= search.salary_min))
        if search.salary_max is not None:
            where.append(or_(Job.salary_min.is_(None), Job.salary_min <= search.salary_max))
    return where


def _board_select(me: uuid.UUID) -> Select:
    saved = SavedJob.user_id.is_not(None).label("saved")
    return (
        select(Job, Company, saved)
        .join(Company, Company.id == Job.company_id)
        .outerjoin(SavedJob, and_(SavedJob.job_id == Job.id, SavedJob.user_id == me))
    )


def _rows(result) -> list[BoardRow]:
    return [(row.Job, row.Company, row.saved) for row in result]


async def search_board(
    session: AsyncSession,
    me: uuid.UUID,
    search: JobSearch,
    *,
    now: datetime,
    limit: int,
    offset: int,
) -> tuple[list[BoardRow], int]:
    """One page of open jobs matching `search`, newest first, and the total."""
    where = _board_filters(search, now)
    total = await session.scalar(select(func.count()).select_from(Job).where(*where))
    result = await session.execute(
        _board_select(me)
        .where(*where)
        .order_by(Job.published_at.desc(), Job.id)
        .limit(limit)
        .offset(offset)
    )
    return _rows(result), total or 0


async def get_board_job(session: AsyncSession, me: uuid.UUID, job_id: uuid.UUID) -> BoardRow | None:
    """Any job by id, with its company and my saved flag. The service decides
    who may see it."""
    result = await session.execute(_board_select(me).where(Job.id == job_id))
    rows = _rows(result)
    return rows[0] if rows else None


async def list_saved(
    session: AsyncSession, me: uuid.UUID, *, limit: int, offset: int
) -> tuple[list[BoardRow], int]:
    """My saved jobs, last saved first, whatever their status now."""
    total = await session.scalar(
        select(func.count()).select_from(SavedJob).where(SavedJob.user_id == me)
    )
    result = await session.execute(
        _board_select(me)
        .where(SavedJob.user_id == me)
        .order_by(SavedJob.created_at.desc(), Job.id)
        .limit(limit)
        .offset(offset)
    )
    return _rows(result), total or 0


async def save_job(session: AsyncSession, me: uuid.UUID, job_id: uuid.UUID) -> None:
    """Saving twice is fine - the second does nothing."""
    await session.execute(
        insert(SavedJob).values(user_id=me, job_id=job_id).on_conflict_do_nothing()
    )
    await session.commit()


async def unsave_job(session: AsyncSession, me: uuid.UUID, job_id: uuid.UUID) -> None:
    await session.execute(
        sql_delete(SavedJob).where(SavedJob.user_id == me, SavedJob.job_id == job_id)
    )
    await session.commit()


async def open_salaries(session: AsyncSession, now: datetime, *, limit: int) -> list[tuple]:
    """(title, level, skills, salary_min, salary_max) of the newest open jobs
    that state a salary."""
    result = await session.execute(
        select(Job.title, Job.level, Job.skills, Job.salary_min, Job.salary_max)
        .where(
            status_filter(JobStatus.OPEN, now),
            or_(Job.salary_min.is_not(None), Job.salary_max.is_not(None)),
        )
        .order_by(Job.published_at.desc(), Job.id)
        .limit(limit)
    )
    return [tuple(row) for row in result.all()]
