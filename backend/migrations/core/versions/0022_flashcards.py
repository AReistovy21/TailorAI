"""Flashcards with spaced repetition.

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-10 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "flashcards",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "area_folder_id",
            sa.Uuid(),
            sa.ForeignKey("file_entries.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "source_file_id",
            sa.Uuid(),
            sa.ForeignKey("file_entries.id", ondelete="SET NULL"),
        ),
        sa.Column("front", sa.String(500), nullable=False),
        sa.Column("back", sa.Text(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("interval_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ease", sa.Float(), nullable=False, server_default="2.5"),
        sa.Column("reps", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("flashcards_user_due_idx", "flashcards", ["user_id", "due_at"])
    op.create_index(
        "flashcards_user_area_idx", "flashcards", ["user_id", "area_folder_id"]
    )


def downgrade() -> None:
    op.drop_index("flashcards_user_area_idx", table_name="flashcards")
    op.drop_index("flashcards_user_due_idx", table_name="flashcards")
    op.drop_table("flashcards")
