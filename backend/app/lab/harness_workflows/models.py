"""Workflows of a harness project and their runs, in the Lab database (P12.3b)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

import app.lab.harness_projects.models  # noqa: F401  # the foreign keys need its table
from app.db.core import Timestamps
from app.db.lab import LabBase

LIVE_STATUSES = ("queued", "running", "waiting_input")


class HarnessWorkflow(Timestamps, LabBase):
    __tablename__ = "harness_workflows"
    __table_args__ = (
        Index(
            "harness_workflows_project_name_key",
            "project_id",
            text("lower(name)"),
            unique=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # The user lives in the Core database: no foreign key across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("harness_projects.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(100))
    graph: Mapped[dict[str, Any]] = mapped_column(JSON)


class HarnessWorkflowRun(LabBase):
    __tablename__ = "harness_workflow_runs"
    __table_args__ = (
        Index(
            "harness_workflow_runs_live_key",
            "workflow_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running', 'waiting_input')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("harness_projects.id", ondelete="CASCADE"), index=True
    )
    workflow_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("harness_workflows.id", ondelete="CASCADE"), index=True
    )
    # The job lives in the Core database: no foreign key across databases.
    job_id: Mapped[uuid.UUID]
    status: Mapped[str] = mapped_column(String(20), default="queued")
    input: Mapped[dict[str, Any]] = mapped_column(JSON)
    node_states: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    error: Mapped[str | None] = mapped_column(String(100))
    # Relative to the data dir (never an absolute host path).
    events_path: Mapped[str] = mapped_column(String(255))
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
