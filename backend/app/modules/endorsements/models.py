"""Endorsements: one person vouching for another, for one job (Modules 5-7).

Recommendations, Employee Referrals and Alumni Referrals share this one table,
told apart by `type` (ADR 0019). Their rules and states are in ADR 0028.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class EndorsementType(StrEnum):
    """Stored as a plain string: the referral types (Sprints 9 and 11) add a
    value here, with no migration."""

    RECOMMENDATION = "recommendation"
    # From someone who works at the hiring company (Module 6, ADR 0032).
    EMPLOYEE_REFERRAL = "employee_referral"


class CompanyStatus(StrEnum):
    """The company's answer to something submitted (ADR 0032, decision 8)."""

    REVIEWED = "reviewed"
    SHORTLISTED = "shortlisted"
    REJECTED = "rejected"


class Initiator(StrEnum):
    """Who started it: the candidate asking (5A), or the endorser offering (5B)."""

    CANDIDATE = "candidate"
    ENDORSER = "endorser"


class EndorsementStatus(StrEnum):
    """Where it stands. The company's pipeline states come in Sprint 12."""

    # Asked by the candidate; waiting for the endorser (5A).
    REQUESTED = "requested"
    # Written by the endorser unasked; waiting for the candidate's consent (5B.4).
    # Nothing reaches the company until they agree.
    AWAITING_CONSENT = "awaiting_consent"
    # Written and sent on to the company.
    SUBMITTED = "submitted"
    # Whoever was waited on said no: the endorser to a request, or the candidate
    # to being put forward. Final for this pair and job.
    DECLINED = "declined"
    # Taken back by either side. The pair may start again.
    WITHDRAWN = "withdrawn"
    # Left unanswered for 7 days, either way round. Worked out when read
    # (`expires_at`); stored only when a new one replaces it. The pair may
    # start again.
    EXPIRED = "expired"


# Statuses that wait on someone's answer, and so can lapse (5A.7).
WAITING = (EndorsementStatus.REQUESTED.value, EndorsementStatus.AWAITING_CONSENT.value)


# Rows that no longer hold the pair's one place for a job (5C.4).
_FINISHED = (EndorsementStatus.WITHDRAWN.value, EndorsementStatus.EXPIRED.value)


class Endorsement(Base):
    __tablename__ = "endorsements"
    __table_args__ = (
        CheckConstraint("candidate_id <> endorser_id", name="ck_endorsements_not_self"),
        # One per pair per job and type (5C.4); a withdrawn or expired one frees it.
        Index(
            "uq_endorsements_active_pair_job",
            "type",
            "job_id",
            "candidate_id",
            "endorser_id",
            unique=True,
            postgresql_where=text(f"status NOT IN {_FINISHED!r}"),
        ),
        # "Requests waiting for me" and "ones I wrote".
        Index("ix_endorsements_endorser_id_status", "endorser_id", "status"),
        # "Referrals I wrote this month", for the limit.
        Index("ix_endorsements_endorser_id_vouched_at", "endorser_id", "vouched_at"),
        # "My recommendations", newest first.
        Index("ix_endorsements_candidate_id_created_at", "candidate_id", "created_at"),
        # A company's view of one job (#147).
        Index("ix_endorsements_job_id_status", "job_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    # Values come from EndorsementType, Initiator and EndorsementStatus.
    type: Mapped[str] = mapped_column(String(30))
    initiated_by: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))

    # Only open jobs can be endorsed, and only drafts can be deleted, so the
    # cascade never removes a real endorsement.
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    candidate_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    endorser_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))

    # Referrals only (ADR 0032). When the referrer put their name to it, which
    # the monthly limit counts, and the short code the three parties quote.
    vouched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    reference_code: Mapped[str | None] = mapped_column(String(12), unique=True, default=None)
    # Taken from the job when the referral reached the company.
    # Empty until the company answers; from then on neither side can withdraw.
    company_status: Mapped[str | None] = mapped_column(String(20), default=None)
    company_responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    bonus_eligible: Mapped[bool | None] = mapped_column(default=None)
    # The candidate turned this recommendation on for their profile (#261).
    # Off by default: one person's words about another are not public on their own.
    show_on_profile: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # The CV the candidate chose from the CV Builder for this request (#170). The
    # endorser reads it only while the request waits; with none (or once that CV
    # is deleted) the uploaded CV is used, as before.
    cv_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cvs.id", ondelete="SET NULL"), default=None, index=True
    )
    # The candidate's note with a request (5A.2).
    request_note: Mapped[str | None] = mapped_column(String(1000), default=None)
    # What the endorser wrote (5A.5).
    recommendation: Mapped[str | None] = mapped_column(Text, default=None)
    # Private to the endorser: never shown to the candidate or the company (5A.6).
    decline_reason: Mapped[str | None] = mapped_column(String(500), default=None)
    withdrawn_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None, index=True
    )

    # When an unanswered request lapses (5A.7).
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # When it was answered: submitted, accepted or declined.
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    @property
    def is_expired(self) -> bool:
        """Left waiting past its date counts as expired, stored or not."""
        if self.status == EndorsementStatus.EXPIRED:
            return True
        return (
            self.status in WAITING
            and self.expires_at is not None
            and self.expires_at <= datetime.now(self.expires_at.tzinfo)
        )

    def __repr__(self) -> str:
        return f"<Endorsement {self.type} status={self.status!r} job={self.job_id}>"
