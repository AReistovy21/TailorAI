"""Quantization runs table (P2.9b).

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-27 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "quantization_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("source_model", sa.String(300), nullable=False),
        sa.Column("method", sa.String(50), nullable=False),
        sa.Column("format", sa.String(50), nullable=False),
        sa.Column("engine", sa.String(100), nullable=False),
        sa.Column("calibration_dataset", sa.String(300), nullable=True),
        sa.Column("recipe_hash", sa.String(64), nullable=False),
        sa.Column("machine_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="quantization_runs_pkey"),
        sa.UniqueConstraint("job_id", name="quantization_runs_job_id_unique"),
    )
    op.create_index("quantization_runs_owner_id_idx", "quantization_runs", ["owner_id"])


def downgrade() -> None:
    op.drop_table("quantization_runs")
