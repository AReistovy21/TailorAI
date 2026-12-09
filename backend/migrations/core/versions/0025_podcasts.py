"""Podcast scripts generated from the user's notes.

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-12 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "podcasts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("style", sa.String(10), nullable=False),
        sa.Column("length", sa.String(6), nullable=False),
        sa.Column("language", sa.String(2), nullable=False, server_default="it"),
        sa.Column("note_ids", JSONB(), nullable=False),
        sa.Column("segments", JSONB(), nullable=False),
        sa.Column(
            "area_folder_id",
            sa.Uuid(),
            sa.ForeignKey("file_entries.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("podcasts_user_created_idx", "podcasts", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("podcasts_user_created_idx", table_name="podcasts")
    op.drop_table("podcasts")
