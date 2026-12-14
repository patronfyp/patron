"""profile show_cv_sections

Revision ID: c4e9a2b7d135
Revises: b3d8f1a6c927
Create Date: 2026-12-13 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4e9a2b7d135"
down_revision: str | Sequence[str] | None = "b3d8f1a6c927"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """CV sections appear on a profile only when their owner turns it on."""
    op.add_column(
        "profiles",
        sa.Column(
            "show_cv_sections", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_column("profiles", "show_cv_sections")
