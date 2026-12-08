"""Jobs whose progress their owner can follow (Core DB)."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


class JobStatus(StrEnum):
    """Lifecycle of a job; succeeded, failed and cancelled are final."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


# The local machine; a plain literal because app/core never imports app/lab.
LOCAL_MACHINE_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
# Google Colab jobs run inside this backend like local ones: no agent, no heartbeat.
COLAB_MACHINE_ID = uuid.UUID("00000000-0000-0000-0000-0000000000c1")


class Job(Timestamps, CoreBase):
    """A long-running job owned by one user."""

    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(
        String(100), default="unknown", server_default="unknown"
    )
    machine_id: Mapped[uuid.UUID] = mapped_column(
        default=LOCAL_MACHINE_ID, server_default=str(LOCAL_MACHINE_ID)
    )
    status: Mapped[str] = mapped_column(String(20), default=JobStatus.QUEUED)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(String(500))
    # Live transfer figures of a download; cleared when the job ends.
    bytes_per_second: Mapped[int | None] = mapped_column(BigInteger)
    eta_seconds: Mapped[int | None] = mapped_column(BigInteger)
    error_code: Mapped[str | None] = mapped_column(String(100))
    # Remote jobs (P11.2): what the agent runs, what it reports, and its liveness.
    params: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    output: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class JobLog(CoreBase):
    """One log line of a job; `seq` counts from 0 without gaps."""

    __tablename__ = "job_logs"
    __table_args__ = (UniqueConstraint("job_id", "seq"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)
    line: Mapped[str] = mapped_column(Text)
