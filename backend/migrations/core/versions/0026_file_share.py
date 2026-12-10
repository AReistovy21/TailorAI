"""Sharing files with other users by email.

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-13 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _fk(table: str) -> sa.ForeignKey:
    return sa.ForeignKey(f"{table}.id", ondelete="CASCADE")


def upgrade() -> None:
    for column in ("created_by_id", "modified_by_id"):
        op.add_column(
            "file_entries",
            sa.Column(
                column, sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")
            ),
        )
        op.execute(f"UPDATE file_entries SET {column} = user_id")
    op.create_table(
        "file_share",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("entry_id", sa.Uuid(), _fk("file_entries"), nullable=False),
        sa.Column("owner_id", sa.Uuid(), _fk("users"), nullable=False),
        sa.Column("grantee_id", sa.Uuid(), _fk("users"), nullable=False),
        sa.Column("perm", sa.String(2), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("perm in ('r', 'w', 'rw')", name="file_share_perm_check"),
        sa.UniqueConstraint(
            "entry_id", "grantee_id", name="file_share_entry_grantee_unique"
        ),
    )
    op.create_index("file_share_grantee_idx", "file_share", ["grantee_id"])
    op.create_table(
        "file_invite",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("entry_id", sa.Uuid(), _fk("file_entries"), nullable=False),
        sa.Column("owner_id", sa.Uuid(), _fk("users"), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("perm", sa.String(2), nullable=False),
        sa.Column("token", sa.String(64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("perm in ('r', 'w', 'rw')", name="file_invite_perm_check"),
        sa.UniqueConstraint("entry_id", "email", name="file_invite_entry_email_unique"),
    )
    op.create_index("file_invite_email_idx", "file_invite", ["email"])


def downgrade() -> None:
    op.drop_column("file_entries", "modified_by_id")
    op.drop_column("file_entries", "created_by_id")
    op.drop_index("file_invite_email_idx", table_name="file_invite")
    op.drop_table("file_invite")
    op.drop_index("file_share_grantee_idx", table_name="file_share")
    op.drop_table("file_share")
