"""Qualifications of a setup (P8.5).

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-05 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column[object]]:
    return [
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
    ]


def upgrade() -> None:
    op.create_table(
        "qualifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("suite_id", sa.String(50), nullable=False),
        sa.Column("suite_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), server_default="queued", nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("model", sa.String(255), nullable=False),
        sa.Column("engine", sa.String(100), nullable=False),
        sa.Column("harness_version", sa.String(50), nullable=False),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="qualifications_pkey"),
        sa.UniqueConstraint("job_id", name="qualifications_job_id_unique"),
    )
    op.create_index("qualifications_owner_id_idx", "qualifications", ["owner_id"])
    op.create_table(
        "qualification_tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("qualification_id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.String(50), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("gates", sa.JSON(), nullable=False),
        sa.Column("harness_run_id", sa.Uuid(), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="qualification_tasks_pkey"),
        sa.ForeignKeyConstraint(
            ["qualification_id"],
            ["qualifications.id"],
            name="qualification_tasks_qualification_id_fkey",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "qualification_id",
            "task_id",
            name="qualification_tasks_qualification_id_task_id_unique",
        ),
    )
    op.create_index(
        "qualification_tasks_qualification_id_idx",
        "qualification_tasks",
        ["qualification_id"],
    )


def downgrade() -> None:
    op.drop_table("qualification_tasks")
    op.drop_table("qualifications")
