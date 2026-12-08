"""Tutor chats and messages.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-09 09:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _now() -> sa.Column[sa.DateTime]:
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )


def upgrade() -> None:
    op.create_table(
        "tutor_chats",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        _now(),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
            name="tutor_chats_user_id_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="tutor_chats_pkey"),
    )
    op.create_index(
        "tutor_chats_user_updated_idx", "tutor_chats", ["user_id", "updated_at"]
    )
    op.create_table(
        "tutor_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("chat_id", sa.Uuid(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("data", postgresql.JSONB(), nullable=False),
        _now(),
        sa.ForeignKeyConstraint(
            ["chat_id"],
            ["tutor_chats.id"],
            ondelete="CASCADE",
            name="tutor_messages_chat_id_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="tutor_messages_pkey"),
        sa.UniqueConstraint("chat_id", "seq", name="tutor_messages_chat_id_seq_unique"),
    )


def downgrade() -> None:
    op.drop_table("tutor_messages")
    op.drop_index("tutor_chats_user_updated_idx", table_name="tutor_chats")
    op.drop_table("tutor_chats")
