"""A user's CVs (Module 2, ADR 0030). One row is one CV the user named, such as
"Backend CV"; its content is one validated JSON document."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CvTemplate(StrEnum):
    """The look of a CV. Stored as a plain string, like the other enums: a new
    template adds a value here, with no migration. All are one column and have
    no images, so a hiring system can read them."""

    CLASSIC = "classic"
    MODERN = "modern"
    COMPACT = "compact"


class Cv(Base):
    __tablename__ = "cvs"
    __table_args__ = (
        # "My CVs", most recently edited first.
        Index("ix_cvs_user_id_updated_at", "user_id", "updated_at"),
        # One default per user, held by the database even if a service has a bug.
        Index(
            "uq_cvs_one_default_per_user",
            "user_id",
            unique=True,
            postgresql_where=text("is_default"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))

    # The user's own label for this version of their CV.
    name: Mapped[str] = mapped_column(String(60))
    # Values come from CvTemplate.
    template: Mapped[str] = mapped_column(String(20))
    # The content, checked by `CvData` before it is saved (ADR 0030, decision 3).
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)

    # Goes up by one on every saved edit. A save names the version it started
    # from, so two open tabs can't overwrite each other (decision 5).
    version: Mapped[int] = mapped_column(default=1, server_default=text("1"))
    is_default: Mapped[bool] = mapped_column(default=False, server_default=text("false"))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<Cv id={self.id} user_id={self.user_id} name={self.name!r}>"
