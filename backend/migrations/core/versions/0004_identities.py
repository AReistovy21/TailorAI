"""Identities: Google and GitHub accounts linked to users (P1b.3).

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-22 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "identities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        *[
            sa.Column(
                name,
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            )
            for name in ("created_at", "updated_at")
        ],
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("identities_user_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("identities_pkey")),
        sa.UniqueConstraint(
            "provider", "subject", name=op.f("identities_provider_unique")
        ),
    )
    op.create_index(op.f("identities_user_id_idx"), "identities", ["user_id"])


def downgrade() -> None:
    op.drop_index(op.f("identities_user_id_idx"), table_name="identities")
    op.drop_table("identities")
