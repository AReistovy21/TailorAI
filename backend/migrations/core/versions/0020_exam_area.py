"""Exams remember the study area they were generated from.

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-09 23:50:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "exams",
        sa.Column(
            "area_folder_id",
            sa.Uuid(),
            sa.ForeignKey("file_entries.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("exams_user_area_idx", "exams", ["user_id", "area_folder_id"])


def downgrade() -> None:
    op.drop_index("exams_user_area_idx", table_name="exams")
    op.drop_column("exams", "area_folder_id")
