"""Data of the job stream's Server-Sent Events."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field

from app.core.jobs.models import Job, JobStatus
from app.core.schemas import ApiModel


class JobStatusEvent(ApiModel):
    """data of the 'status' event."""

    model_config = ConfigDict(from_attributes=True)

    status: JobStatus
    progress: int = Field(ge=0, le=100)
    message: str | None
    # Set only while a download runs.
    bytes_per_second: int | None = None
    eta_seconds: int | None = None


class JobDoneEvent(ApiModel):
    """data of the final 'done' event."""

    status: Literal["succeeded"] = "succeeded"
    progress: Literal[100] = 100
    message: str | None


class JobErrorEvent(ApiModel):
    """data of the final 'error' event."""

    status: Literal["failed"] = "failed"
    code: str
    message: str


class JobLogEvent(ApiModel):
    """data of the 'log' event."""

    model_config = ConfigDict(from_attributes=True)

    seq: int
    line: str


class JobCreate(ApiModel):
    """Body of POST /api/lab/jobs."""

    model_config = ConfigDict(extra="forbid")

    kind: str = Field(min_length=1, max_length=100)
    machine_id: uuid.UUID | None = None


class JobRead(ApiModel):
    """A job as returned by start and cancel."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    machine_id: uuid.UUID
    status: JobStatus
    progress: int = Field(ge=0, le=100)
    message: str | None
    created_at: datetime


class JobErrorRead(ApiModel):
    code: str
    message: str


class JobDetail(ApiModel):
    """A job with its error and output (`contracts/P11.3.openapi.json`)."""

    id: uuid.UUID
    kind: str
    status: JobStatus
    machine_id: uuid.UUID
    output: dict[str, object] | None
    error: JobErrorRead | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None

    @classmethod
    def from_job(cls, job: Job) -> "JobDetail":
        is_final = job.status in FINAL_STATUSES
        error = None
        if job.error_code is not None:
            error = JobErrorRead(code=job.error_code, message=job.message or "")
        return cls(
            id=job.id,
            kind=job.kind,
            status=JobStatus(job.status),
            machine_id=job.machine_id,
            output=job.output,
            error=error,
            created_at=job.created_at,
            started_at=job.started_at,
            # no finish column: a final job is not written again after it ends
            finished_at=job.updated_at if is_final else None,
        )


FINAL_STATUSES = frozenset({JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED})
