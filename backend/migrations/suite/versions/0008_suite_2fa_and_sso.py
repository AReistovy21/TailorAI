"""Add 2FA TOTP and external OAuth/SSO fields to Suite users.

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-15 21:10:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("totp_secret", sa.String(length=64), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column(
            "totp_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "auth_provider",
            sa.String(length=20),
            server_default=sa.text("'local'"),
            nullable=False,
        ),
    )
    op.add_column(
        "users", sa.Column("external_subject", sa.String(length=255), nullable=True)
    )
    op.create_index(op.f("users_external_subject_idx"), "users", ["external_subject"])


def downgrade() -> None:
    op.drop_index(op.f("users_external_subject_idx"), table_name="users")
    op.drop_column("users", "external_subject")
    op.drop_column("users", "auth_provider")
    op.drop_column("users", "totp_enabled")
    op.drop_column("users", "totp_secret")
