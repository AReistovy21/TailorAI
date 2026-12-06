"""Harness plugins: remote MCP servers and per-tool policies (P12.12).

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-06 22:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("harness_plugins", sa.Column("remote", sa.JSON(), nullable=True))
    op.add_column(
        "harness_plugins",
        sa.Column(
            "tool_policies", sa.JSON(), nullable=False, server_default=sa.text("'{}'")
        ),
    )


def downgrade() -> None:
    op.drop_column("harness_plugins", "tool_policies")
    op.drop_column("harness_plugins", "remote")
