"""profile github_url and portfolio_url

Revision ID: b3d8f1a6c927
Revises: a7c1e5d9b204
Create Date: 2026-12-13 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b3d8f1a6c927"
down_revision: str | Sequence[str] | None = "a7c1e5d9b204"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Links a person adds to their profile, next to LinkedIn."""
    op.add_column("profiles", sa.Column("github_url", sa.String(length=255), nullable=True))
    op.add_column("profiles", sa.Column("portfolio_url", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("profiles", "portfolio_url")
    op.drop_column("profiles", "github_url")
