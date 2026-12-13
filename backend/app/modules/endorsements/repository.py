"""Database queries for endorsements - no business decisions here.

A list page is three queries whatever its size: the count, the rows (each with
its job and company, by join), and the people on them (connections service).
"""

import uuid
from datetime import datetime

from sqlalchemy import ColumnElement, and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import User
from app.modules.companies.models import Company
from app.modules.connections.models import Connection
from app.modules.jobs.models import Job
from app.modules.verification.models import EmailVerification, VerificationKind

from .models import _FINISHED, WAITING, Endorsement, EndorsementStatus

Row = tuple[Endorsement, Job, Company]


def status_filter(status: str, now: datetime) -> ColumnElement[bool]:
    """The SQL for a displayed status: one left waiting past its date is
    "expired" whether or not that was stored, and no longer "requested" or
    "awaiting_consent"."""
    if status == EndorsementStatus.EXPIRED:
        lapsed = and_(Endorsement.status.in_(WAITING), Endorsement.expires_at <= now)
        return or_(Endorsement.status == EndorsementStatus.EXPIRED, lapsed)
    if status in WAITING:
        return and_(
            Endorsement.status == status,
            or_(Endorsement.expires_at.is_(None), Endorsement.expires_at > now),
        )
    return Endorsement.status == status


def _with_job():
    return (
        select(Endorsement, Job, Company)
        .join(Job, Job.id == Endorsement.job_id)
        .join(Company, Company.id == Job.company_id)
    )


async def get(session: AsyncSession, endorsement_id: uuid.UUID) -> Row | None:
    """One endorsement with its job and company."""
    row = (await session.execute(_with_job().where(Endorsement.id == endorsement_id))).first()
    return (row.Endorsement, row.Job, row.Company) if row else None


async def get_holding_place(
    session: AsyncSession,
    *,
    type: str,
    job_id: uuid.UUID,
    candidate_id: uuid.UUID,
    endorser_id: uuid.UUID,
) -> Endorsement | None:
    """The row holding this pair's one place for this job (5C.4), if any.
    Uses `uq_endorsements_active_pair_job`."""
    result = await session.execute(
        select(Endorsement).where(
            Endorsement.type == type,
            Endorsement.job_id == job_id,
            Endorsement.candidate_id == candidate_id,
            Endorsement.endorser_id == endorser_id,
            Endorsement.status.not_in(_FINISHED),
        )
    )
    return result.scalar_one_or_none()


async def add(session: AsyncSession, endorsement: Endorsement) -> Endorsement:
    session.add(endorsement)
    await session.commit()
    await session.refresh(endorsement)
    return endorsement


async def save(session: AsyncSession, endorsement: Endorsement) -> Endorsement:
    await session.commit()
    await session.refresh(endorsement)
    return endorsement


async def lock_user(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Hold the user's row until the transaction ends, so two referrals written
    at once can't both pass the monthly limit."""
    await session.execute(select(User.id).where(User.id == user_id).with_for_update())


async def count_vouched_since(
    session: AsyncSession, endorser_id: uuid.UUID, *, type: str, since: datetime
) -> int:
    """How many of this type the endorser has written since `since`, whatever
    happened to them after. Served by `ix_endorsements_endorser_id_vouched_at`."""
    return await session.scalar(
        select(func.count())
        .select_from(Endorsement)
        .where(
            Endorsement.endorser_id == endorser_id,
            Endorsement.type == type,
            Endorsement.vouched_at >= since,
        )
    )


async def reference_code_taken(session: AsyncSession, code: str) -> bool:
    found = await session.scalar(select(Endorsement.id).where(Endorsement.reference_code == code))
    return found is not None


async def connections_with_work_email(
    session: AsyncSession, user_id: uuid.UUID, domain: str, *, limit: int
) -> list[uuid.UUID]:
    """The user's connections who have confirmed a work email on `domain` or a
    subdomain of it: the ones who can refer into that company. One query."""
    email_domain = func.split_part(EmailVerification.email, "@", 2)
    other = case(
        (Connection.user_a_id == user_id, Connection.user_b_id), else_=Connection.user_a_id
    )
    result = await session.scalars(
        select(other)
        .join(EmailVerification, EmailVerification.user_id == other)
        .where(
            or_(Connection.user_a_id == user_id, Connection.user_b_id == user_id),
            EmailVerification.kind == VerificationKind.EMPLOYER,
            EmailVerification.verified_at.is_not(None),
            or_(email_domain == domain, email_domain.endswith("." + domain, autoescape=True)),
        )
        .distinct()
        .limit(limit)
    )
    return list(result)


async def list_for(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    side: str,
    type: str,
    status: str | None,
    now: datetime,
    limit: int,
    offset: int,
) -> tuple[list[Row], int]:
    """My endorsements on one side, newest first, with a total.

    Served by `ix_endorsements_candidate_id_created_at` (candidate side) and
    `ix_endorsements_endorser_id_status` (endorser side)."""
    mine = (
        Endorsement.candidate_id == user_id
        if side == "candidate"
        else Endorsement.endorser_id == user_id
    )
    conditions = [mine, Endorsement.type == type]
    if status is not None:
        conditions.append(status_filter(status, now))

    total = await session.scalar(select(func.count()).select_from(Endorsement).where(*conditions))
    result = await session.execute(
        _with_job()
        .where(*conditions)
        .order_by(Endorsement.created_at.desc(), Endorsement.id)
        .limit(limit)
        .offset(offset)
    )
    return [(row.Endorsement, row.Job, row.Company) for row in result], total or 0


async def list_submitted_for_job(
    session: AsyncSession, job_id: uuid.UUID, *, types: list[str], limit: int, offset: int
) -> tuple[list[Endorsement], int]:
    """The endorsements a company may see for one job: submitted ones only,
    most recently submitted first, with a total. Served by
    `ix_endorsements_job_id_status`."""
    where = [
        Endorsement.job_id == job_id,
        Endorsement.type.in_(types),
        Endorsement.status == EndorsementStatus.SUBMITTED,
    ]
    total = await session.scalar(select(func.count()).select_from(Endorsement).where(*where))
    rows = await session.scalars(
        select(Endorsement)
        .where(*where)
        .order_by(Endorsement.responded_at.desc(), Endorsement.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def list_submitted_about(
    session: AsyncSession, candidate_id: uuid.UUID, ids: list[uuid.UUID], *, type: str
) -> list[Endorsement]:
    """Those of `ids` that are submitted and about this candidate. Any other
    id (someone else's, withdrawn, unknown) is simply not returned. One query."""
    if not ids:
        return []
    rows = await session.scalars(
        select(Endorsement).where(
            Endorsement.id.in_(ids),
            Endorsement.candidate_id == candidate_id,
            Endorsement.type == type,
            Endorsement.status == EndorsementStatus.SUBMITTED,
        )
    )
    return list(rows)


async def submitted_counts(
    session: AsyncSession, job_ids: list[uuid.UUID], *, types: list[str]
) -> dict[uuid.UUID, int]:
    """How many submitted endorsements each job has. One grouped query."""
    if not job_ids:
        return {}
    rows = await session.execute(
        select(Endorsement.job_id, func.count())
        .where(
            Endorsement.job_id.in_(job_ids),
            Endorsement.type.in_(types),
            Endorsement.status == EndorsementStatus.SUBMITTED,
        )
        .group_by(Endorsement.job_id)
    )
    return dict(rows.all())


async def lock(session: AsyncSession, endorsement: Endorsement) -> None:
    """Re-read it holding its row until the commit, so a withdrawal and the
    company's answer can't both go through."""
    await session.refresh(endorsement, with_for_update=True)


async def count_submitted_about(session: AsyncSession, candidate_id: uuid.UUID) -> dict[str, int]:
    """How many submitted endorsements of each type this person has received."""
    rows = await session.execute(
        select(Endorsement.type, func.count())
        .where(
            Endorsement.candidate_id == candidate_id,
            Endorsement.status == EndorsementStatus.SUBMITTED,
        )
        .group_by(Endorsement.type)
    )
    return dict(rows.all())


async def list_for_profile(
    session: AsyncSession, candidate_id: uuid.UUID, *, type: str, only_shown: bool, limit: int
) -> list[tuple[Endorsement, Job, Company]]:
    """Submitted endorsements about this person, newest first, with their job."""
    stmt = (
        select(Endorsement, Job, Company)
        .join(Job, Job.id == Endorsement.job_id)
        .join(Company, Company.id == Job.company_id)
        .where(
            Endorsement.candidate_id == candidate_id,
            Endorsement.type == type,
            Endorsement.status == EndorsementStatus.SUBMITTED,
        )
        .order_by(Endorsement.responded_at.desc().nulls_last(), Endorsement.id)
        .limit(limit)
    )
    if only_shown:
        stmt = stmt.where(Endorsement.show_on_profile.is_(True))
    return [(e, job, company) for e, job, company in (await session.execute(stmt)).all()]
