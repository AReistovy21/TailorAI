"""API schemas of harness runs (`contracts/P8.2.openapi.json`)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel

type HarnessReason = Literal[
    "harness_not_installed",
    "harness_version_mismatch",
    "sandbox_unavailable",
    "engine_not_running",
    "platform_unsupported",
]
type HarnessRunStatus = Literal["queued", "running", "succeeded", "failed", "cancelled"]
type HarnessEventType = Literal[
    "session",
    "status",
    "thinking",
    "text",
    "tool_call",
    "tool_result",
    "final",
    "error",
]


class HarnessStatusRead(ApiModel):
    """Whether a harness run can start on this machine."""

    available: bool
    reasons: list[HarnessReason]
    dsh_version: str | None
    pinned_version: str
    sandbox_rootless: bool


class HarnessRunCreate(ApiModel):
    """Body of `POST /api/lab/harness/runs`."""

    model_config = ConfigDict(extra="forbid")

    task: str = Field(
        min_length=1, max_length=8000, pattern=r"^[^@]"
    )  # pi reads `@path` as a file
    max_minutes: int = Field(default=20, ge=1, le=60)


class HarnessRunRead(ApiModel):
    """One harness run."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_id: uuid.UUID
    task: str
    status: HarnessRunStatus
    final_reason: str | None
    error_code: str | None
    event_count: int
    created_at: datetime
    finished_at: datetime | None


class HarnessRunList(ApiModel):
    items: list[HarnessRunRead]
    total: int


class HarnessEventRead(ApiModel):
    """A normalized dsh event, long strings truncated."""

    index: int
    type: HarnessEventType
    at: datetime
    data: dict[str, object]


class HarnessEventList(ApiModel):
    items: list[HarnessEventRead]
    total: int


class HarnessPageQuery(ApiModel):
    """`?limit=&offset=` with the contract's bounds (up to 500)."""

    model_config = ConfigDict(extra="ignore")

    limit: int = Field(default=100, ge=1, le=500)
    offset: int = Field(default=0, ge=0)
