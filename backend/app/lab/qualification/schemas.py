"""API schemas of qualifications (`contracts/P8.5.openapi.json`)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel
from app.lab.qualification.gates import GateName

type QualificationStatus = Literal[
    "queued", "running", "succeeded", "failed", "cancelled"
]
type TaskStatus = Literal["pending", "running", "scored", "harness_failed", "cancelled"]


class QualificationTaskInfo(ApiModel):
    id: str
    title: str


class QualificationSuiteRead(ApiModel):
    id: str
    version: int
    title: str
    tasks: list[QualificationTaskInfo]


class QualificationSuiteList(ApiModel):
    items: list[QualificationSuiteRead]
    total: int


class QualificationCreate(ApiModel):
    """Body of `POST /api/lab/qualifications`."""

    model_config = ConfigDict(extra="forbid")

    suite_id: str = Field(min_length=1, max_length=50)
    max_minutes_per_task: int = Field(default=10, ge=1, le=30)


class GateOutcomeRead(ApiModel):
    name: GateName
    passed: bool


class TaskOutcomeRead(ApiModel):
    task_id: str
    status: TaskStatus
    score: float | None
    gates: list[GateOutcomeRead]
    harness_run_id: uuid.UUID | None


class SetupRead(ApiModel):
    model: str
    engine: str
    harness_version: str
    suite_version: int


class QualificationRead(ApiModel):
    id: uuid.UUID
    job_id: uuid.UUID
    suite_id: str
    status: QualificationStatus
    score: float | None
    setup: SetupRead
    tasks: list[TaskOutcomeRead]
    error_code: str | None
    created_at: datetime
    finished_at: datetime | None


class QualificationList(ApiModel):
    items: list[QualificationRead]
    total: int


class QualificationPageQuery(ApiModel):
    """`?limit=&offset=` with the contract's bounds (default 20)."""

    model_config = ConfigDict(extra="ignore")

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
