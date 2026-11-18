"""Data of the job stream's Server-Sent Events."""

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
