"""Harness workflows and their runs (P12.3b).

Revision ID: 0016
Revises: 0014
Create Date: 2026-12-06 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "harness_workflows",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("graph", sa.JSON(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name="harness_workflows_pkey"),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["harness_projects.id"],
            name="harness_workflows_project_id_fkey",
            ondelete="CASCADE",
        ),
    )
    op.create_index("harness_workflows_owner_id_idx", "harness_workflows", ["owner_id"])
    op.create_index(
        "harness_workflows_project_name_key",
        "harness_workflows",
        ["project_id", sa.text("lower(name)")],
        unique=True,
    )
    op.create_table(
        "harness_workflow_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("input", sa.JSON(), nullable=False),
        sa.Column("node_states", sa.JSON(), nullable=False),
        sa.Column("error", sa.String(100), nullable=True),
        sa.Column("events_path", sa.String(255), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="harness_workflow_runs_pkey"),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["harness_projects.id"],
            name="harness_workflow_runs_project_id_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workflow_id"],
            ["harness_workflows.id"],
            name="harness_workflow_runs_workflow_id_fkey",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "harness_workflow_runs_owner_id_idx", "harness_workflow_runs", ["owner_id"]
    )
    op.create_index(
        "harness_workflow_runs_project_id_idx", "harness_workflow_runs", ["project_id"]
    )
    op.create_index(
        "harness_workflow_runs_workflow_id_idx",
        "harness_workflow_runs",
        ["workflow_id"],
    )
    # One live run per workflow, enforced by the database too.
    op.create_index(
        "harness_workflow_runs_live_key",
        "harness_workflow_runs",
        ["workflow_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running', 'waiting_input')"),
    )


def downgrade() -> None:
    op.drop_table("harness_workflow_runs")
    op.drop_table("harness_workflows")
