"""Folders and files of a user (bytes on disk, facts in the row).

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-09 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "file_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("rel_path", sa.String(2000), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=True),
        sa.Column("sha256", sa.String(64), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        *(
            sa.Column(
                name,
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            )
            for name in ("created_at", "updated_at")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
            name="file_entries_user_id_fkey",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["file_entries.id"],
            ondelete="CASCADE",
            name="file_entries_parent_id_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="file_entries_pkey"),
    )
    op.create_index(
        "file_entries_user_path_idx",
        "file_entries",
        ["user_id", "rel_path"],
        unique=True,
    )
    op.create_index("file_entries_parent_idx", "file_entries", ["user_id", "parent_id"])


def downgrade() -> None:
    op.drop_table("file_entries")
