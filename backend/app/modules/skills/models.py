"""The skills people use on Patron (#174, ADR 0031): what the autocomplete
suggests. One row per skill, found by its lowercase key, so "Python" and
"python" are one skill."""

import uuid

from sqlalchemy import String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Skill(Base):
    __tablename__ = "skills"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # How it is written when suggested: the spelling first used.
    name: Mapped[str] = mapped_column(String(50))
    # Lowercase, trimmed: the skill's identity. Unique. Compared byte by byte
    # ("C" collation), so the unique index also answers "starts with" searches
    # as a range, however Postgres plans the query.
    key: Mapped[str] = mapped_column(String(50, collation="C"), unique=True)
    # How many times someone has added it to a profile or a job. Never goes down.
    uses: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    # A skill from a vetted list (#176): always suggested, however few use it.
    curated: Mapped[bool] = mapped_column(default=False, server_default=text("false"))

    def __repr__(self) -> str:
        return f"<Skill {self.key!r} uses={self.uses}>"
