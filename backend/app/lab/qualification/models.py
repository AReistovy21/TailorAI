"""Qualifications of a setup and their task outcomes, in the Lab database (P8.5)."""

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import Timestamps
from app.db.lab import LabBase


class Qualification(Timestamps, LabBase):
    """One suite run on one setup as a job; the setup is recorded with the score."""

    __tablename__ = "qualifications"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # User and job live in the Core database: no foreign keys across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    job_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    suite_id: Mapped[str] = mapped_column(String(50))
    suite_version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    score: Mapped[float | None] = mapped_column(Float)
    model: Mapped[str] = mapped_column(String(255))
    engine: Mapped[str] = mapped_column(String(100))
    harness_version: Mapped[str] = mapped_column(String(50))
    error_code: Mapped[str | None] = mapped_column(String(100))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QualificationTask(Timestamps, LabBase):
    """The outcome of one task of a qualification."""

    __tablename__ = "qualification_tasks"
    __table_args__ = (UniqueConstraint("qualification_id", "task_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    qualification_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("qualifications.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[str] = mapped_column(String(50))
    position: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    score: Mapped[float | None] = mapped_column(Float)
    # [{"name": "syntax", "passed": true}, ...]
    gates: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    harness_run_id: Mapped[uuid.UUID | None] = mapped_column()
