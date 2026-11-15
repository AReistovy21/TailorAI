"""Add auth_logs table for authentication audit and retention.

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-15 21:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "auth_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("event", sa.String(length=40), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("auth_logs_user_id_fkey"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("auth_logs_pkey")),
    )
    op.create_index(op.f("auth_logs_user_id_idx"), "auth_logs", ["user_id"])
    op.create_index(op.f("auth_logs_created_at_idx"), "auth_logs", ["created_at"])


def downgrade() -> None:
    op.drop_index(op.f("auth_logs_created_at_idx"), table_name="auth_logs")
    op.drop_index(op.f("auth_logs_user_id_idx"), table_name="auth_logs")
    op.drop_table("auth_logs")
