"""Jobs get kind and machine, cancelled status, and a log table (P1.3).

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-18 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LOCAL_MACHINE_ID = "00000000-0000-0000-0000-000000000001"


def upgrade() -> None:
    op.add_column(
        "jobs",
        sa.Column(
            "kind", sa.String(length=100), server_default="unknown", nullable=False
        ),
    )
    op.add_column(
        "jobs",
        sa.Column(
            "machine_id", sa.Uuid(), server_default=LOCAL_MACHINE_ID, nullable=False
        ),
    )
    op.create_table(
        "job_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("line", sa.String(length=2000), nullable=False),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["jobs.id"],
            name=op.f("job_logs_job_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("job_logs_pkey")),
        sa.UniqueConstraint("job_id", "seq", name=op.f("job_logs_job_id_unique")),
    )


def downgrade() -> None:
    op.drop_table("job_logs")
    op.drop_column("jobs", "machine_id")
    op.drop_column("jobs", "kind")
