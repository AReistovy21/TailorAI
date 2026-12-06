"""API shape of workflows and runs (`contracts/P12.3.openapi.json`)."""

import json
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, ConfigDict, Field, StringConstraints

from app.core.schemas import ApiModel, PageQuery

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
MAX_JSON_BYTES = 64 * 1024


def _small_json(value: dict[str, Any]) -> dict[str, Any]:
    if len(json.dumps(value).encode()) > MAX_JSON_BYTES:
        raise ValueError(f"must be at most {MAX_JSON_BYTES} bytes of JSON")
    return value


SmallJson = Annotated[dict[str, Any], AfterValidator(_small_json)]
RunStatus = Literal[
    "queued", "running", "waiting_input", "succeeded", "failed", "cancelled"
]
NodeStatus = Literal[
    "pending",
    "running",
    "waiting_input",
    "succeeded",
    "failed",
    "skipped",
    "cancelled",
]


class _Strict(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")


class WorkflowWrite(_Strict):
    name: Name
    graph: dict[str, Any]


class WorkflowRead(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    graph: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class WorkflowList(ApiModel):
    items: list[WorkflowRead]
    total: int


class WorkflowRunCreate(_Strict):
    input: SmallJson = Field(default_factory=dict)


class WorkflowResume(_Strict):
    node_id: str = Field(min_length=1, max_length=100)
    data: SmallJson = Field(default_factory=dict)


class NodeStateRead(ApiModel):
    node_id: str
    status: NodeStatus
    iter: int | None = None


class WorkflowRunRead(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(from_attributes=True)

    id: UUID
    workflow_id: UUID
    project_id: UUID
    job_id: UUID
    status: RunStatus
    input: dict[str, Any]
    error: str | None
    node_states: list[NodeStateRead]
    started_at: datetime
    finished_at: datetime | None


class WorkflowRunList(ApiModel):
    items: list[WorkflowRunRead]
    total: int


class RunListQuery(PageQuery):
    workflow_id: UUID | None = None


class RunChange(ApiModel):
    path: str
    status: Literal["added", "modified", "removed"]
    diff: str


class RunChangeList(ApiModel):
    items: list[RunChange]
