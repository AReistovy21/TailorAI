"""Data of the job stream's Server-Sent Events."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field

from app.core.jobs.models import JobStatus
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
