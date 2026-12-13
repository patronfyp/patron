"""endorsement show_on_profile

Revision ID: a7c1e5d9b204
Revises: f8e5e331c488
Create Date: 2026-12-13 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7c1e5d9b204"
down_revision: str | Sequence[str] | None = "f8e5e331c488"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """A recommendation appears on a profile only when its subject turns it on (#261)."""
    op.add_column(
        "endorsements",
        sa.Column("show_on_profile", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("endorsements", "show_on_profile")
