"""Review log of the flashcards, for the study statistics.

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-11 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "flashcard_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "card_id",
            sa.Uuid(),
            sa.ForeignKey("flashcards.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "area_folder_id",
            sa.Uuid(),
            sa.ForeignKey("file_entries.id", ondelete="SET NULL"),
        ),
        sa.Column("grade", sa.String(5), nullable=False),
        sa.Column("interval_before", sa.Integer(), nullable=False),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "flashcard_reviews_user_at_idx", "flashcard_reviews", ["user_id", "reviewed_at"]
    )
    op.create_index(
        "flashcard_reviews_user_area_idx",
        "flashcard_reviews",
        ["user_id", "area_folder_id"],
    )
    op.create_index("flashcard_reviews_card_idx", "flashcard_reviews", ["card_id"])


def downgrade() -> None:
    op.drop_index("flashcard_reviews_card_idx", table_name="flashcard_reviews")
    op.drop_index("flashcard_reviews_user_area_idx", table_name="flashcard_reviews")
    op.drop_index("flashcard_reviews_user_at_idx", table_name="flashcard_reviews")
    op.drop_table("flashcard_reviews")
