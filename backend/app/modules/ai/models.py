"""Cached AI answers (Module 10, ADR 0027). The same question is never sent to
the model twice: a match explanation, a job description or a CV review is
kept here under a hash of everything that went into it."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AiTaskKind(StrEnum):
    """What the answer is for. Stored as a plain string, like `NotificationType`:
    a new AI feature adds a value here, with no migration.

    Each feature (#141, #142, #146, #149) adds its own value when it is built.
    """

    JOB_DESCRIPTION = "job_description"
    MATCH_EXPLANATION = "match_explanation"
    RECOMMENDATION_DRAFT = "recommendation_draft"
    REFERRAL_DRAFT = "referral_draft"
    CV_IMPROVE = "cv_improve"
    CV_WRITE = "cv_write"
    CV_BUILD = "cv_build"
    REQUEST_NOTE = "request_note"
    SALARY_ESTIMATE = "salary_estimate"
    CV_TAILOR = "cv_tailor"
    CV_REVIEW = "cv_review"
    RECOMMENDER_REASONS = "recommender_reasons"
    REFERRER_REASONS = "referrer_reasons"


class AiResult(Base):
    __tablename__ = "ai_results"
    # One answer per question. The unique index is also the cache lookup.
    __table_args__ = (UniqueConstraint("kind", "input_hash", name="uq_ai_results_kind_input_hash"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    # Values come from AiTaskKind.
    kind: Mapped[str] = mapped_column(String(40))
    # SHA-256 (hex) of the prompt version and everything sent to the model.
    # No user id: the hash already covers the input, and nothing personal is sent.
    input_hash: Mapped[str] = mapped_column(String(64))
    # The model's answer, after it passed its schema check.
    output: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # Which model answered, so a model change can be traced or re-asked.
    model: Mapped[str] = mapped_column(String(100))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self) -> str:
        return f"<AiResult kind={self.kind!r} model={self.model!r}>"
