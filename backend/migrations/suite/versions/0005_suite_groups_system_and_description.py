"""Add description and is_system to Suite groups.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-15 19:45:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "groups", sa.Column("description", sa.String(length=255), nullable=True)
    )
    op.add_column(
        "groups",
        sa.Column(
            "is_system",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("groups", "is_system")
    op.drop_column("groups", "description")
