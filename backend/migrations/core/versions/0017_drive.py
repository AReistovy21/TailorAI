"""Google Drive sync: the chosen folder and the file mapping.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-09 21:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "drive_sync",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("drive_folder_id", sa.String(100), nullable=False),
        sa.Column("drive_folder_name", sa.String(500), nullable=False),
        sa.Column("target_folder_id", sa.Uuid(), nullable=True),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
            name="drive_sync_user_id_fkey",
        ),
        sa.ForeignKeyConstraint(
            ["target_folder_id"],
            ["file_entries.id"],
            ondelete="SET NULL",
            name="drive_sync_target_folder_id_fkey",
        ),
        sa.PrimaryKeyConstraint("user_id", name="drive_sync_pkey"),
    )
    op.create_table(
        "drive_files",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("drive_file_id", sa.String(100), nullable=False),
        sa.Column("entry_id", sa.Uuid(), nullable=False),
        sa.Column("fingerprint", sa.String(100), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
            name="drive_files_user_id_fkey",
        ),
        sa.ForeignKeyConstraint(
            ["entry_id"],
            ["file_entries.id"],
            ondelete="CASCADE",
            name="drive_files_entry_id_fkey",
        ),
        sa.PrimaryKeyConstraint("user_id", "drive_file_id", name="drive_files_pkey"),
    )


def downgrade() -> None:
    op.drop_table("drive_files")
    op.drop_table("drive_sync")
