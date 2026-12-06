"""Harness projects: model download and source (P12.4b).

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-06 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "harness_projects", sa.Column("model_download_id", sa.Uuid(), nullable=True)
    )
    op.add_column("harness_projects", sa.Column("source", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("harness_projects", "source")
    op.drop_column("harness_projects", "model_download_id")
