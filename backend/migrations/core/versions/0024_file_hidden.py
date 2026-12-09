"""Hide files and folders from the tutor, graph, exams and search.

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-11 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "file_entries",
        sa.Column("hidden", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index(
        "file_entries_hidden_folder_idx",
        "file_entries",
        ["user_id"],
        postgresql_where=sa.text("hidden AND kind = 'folder'"),
    )


def downgrade() -> None:
    op.drop_index("file_entries_hidden_folder_idx", table_name="file_entries")
    op.drop_column("file_entries", "hidden")
