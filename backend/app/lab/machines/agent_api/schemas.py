"""API shape of the agent channel (`contracts/P11.2.openapi.json`)."""

import json
from typing import Annotated, Literal
from uuid import UUID

from pydantic import ConfigDict, Field, StringConstraints, field_validator

from app.core.schemas import ApiModel

JobType = Literal["hardware_probe", "echo", "model_download"]
Text = Annotated[str, StringConstraints(max_length=200)]
MAX_OUTPUT_BYTES = 64 * 1024
MAX_OUTPUT_DEPTH = 20


class _Request(ApiModel):
    model_config = ConfigDict(extra="forbid")


class AgentGpu(_Request):
    name: Text
    vram_total_mb: int = Field(ge=0)
    vram_free_mb: int = Field(ge=0)


class AgentHardware(_Request):
    """Same fields as the hardware of this machine, so the UI shows both alike."""

    os: Text
    os_version: Text
    cpu_count: int = Field(ge=0)
    ram_total_bytes: int = Field(ge=0)
    disk_free_bytes: int = Field(ge=0)
    gpus: list[AgentGpu] = Field(max_length=16)


class Hello(_Request):
    agent_version: Annotated[str, StringConstraints(min_length=1, max_length=50)]
    hardware: AgentHardware
    allowed_job_types: list[Text] = Field(default_factory=list, max_length=50)


class HelloReply(ApiModel):
    machine_id: UUID
    allowed_job_types: list[JobType]


class AgentJob(ApiModel):
    id: UUID
    type: JobType
    params: dict[str, object]
    timeout_seconds: int = Field(ge=1)


class PollReply(ApiModel):
    job: AgentJob | None


class LogBatch(_Request):
    # The 500 lines / 64 KB limits answer 413, so they are checked by the service.
    lines: list[str]


class LogReply(ApiModel):
    cancel_requested: bool


class JobError(_Request):
    code: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,99}$")]
    message: Annotated[str, StringConstraints(max_length=500)] = ""


class JobResult(_Request):
    status: Literal["succeeded", "failed", "cancelled"]
    error: JobError | None = None
    output: dict[str, object] | None = None

    @field_validator("output")
    @classmethod
    def _bounded(cls, output: dict[str, object] | None) -> dict[str, object] | None:
        if output is None:
            return None
        if _depth(output) > MAX_OUTPUT_DEPTH:
            raise ValueError(f"output nests deeper than {MAX_OUTPUT_DEPTH} levels")
        if len(json.dumps(output).encode()) > MAX_OUTPUT_BYTES:
            raise ValueError("output is over 64 KB")
        return output


def _depth(value: object, level: int = 1) -> int:
    """Nesting depth, stopping early once past the cap."""
    if level > MAX_OUTPUT_DEPTH:
        return level
    if isinstance(value, dict):
        children: list[object] = list(value.values())
    elif isinstance(value, list):
        children = value
    else:
        return level
    return max((_depth(child, level + 1) for child in children), default=level)


class DownloadOutput(_Request):
    """Output of a finished `model_download`: what the agent says it measured on its
    disk. Checked for shape only; the server cannot verify the hash."""

    path_name: Annotated[str, StringConstraints(min_length=1, max_length=400)]
    size: Annotated[int, Field(ge=0, strict=True)]
    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
