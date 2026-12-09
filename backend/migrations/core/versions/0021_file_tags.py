"""Tags on files.

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-10 09:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "file_tags",
        sa.Column(
            "entry_id",
            sa.Uuid(),
            sa.ForeignKey("file_entries.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("tag", sa.String(30), primary_key=True),
        sa.Column("source", sa.String(4), nullable=False, server_default="user"),
    )
    op.create_index("file_tags_user_tag_idx", "file_tags", ["user_id", "tag"])


def downgrade() -> None:
    op.drop_index("file_tags_user_tag_idx", table_name="file_tags")
    op.drop_table("file_tags")
