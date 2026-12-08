"""Users get approved_at; existing users count as approved.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-06 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True)
    )
    # Unverified rows stay unapproved: nobody has proved they own the email.
    op.execute(
        "UPDATE users SET approved_at = created_at WHERE email_verified_at IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_column("users", "approved_at")
