"""API shape of the machines list."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import ConfigDict, StringConstraints

from app.core.schemas import ApiModel
from app.lab.hardware.schemas import HardwareRead
from app.lab.machines import service
from app.lab.machines.models import RemoteDownload, RemoteMachine
from app.lab.machines.service import Machine
from app.lab.machines.target import JobType

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class MachineRead(ApiModel):
    id: UUID
    name: str
    is_local: bool
    status: Literal["pending", "online", "busy", "offline"]
    last_seen_at: datetime | None = None
    hardware: dict[str, Any] | None = None

    @classmethod
    def from_domain(cls, machine: Machine) -> "MachineRead":
        return cls(
            id=machine.id,
            name=machine.name,
            is_local=machine.is_local,
            status="online",
            hardware=HardwareRead.from_domain(machine.hardware).model_dump(
                by_alias=True, mode="json"
            ),
        )

    @classmethod
    def from_remote(
        cls, machine: RemoteMachine, is_busy: bool = False
    ) -> "MachineRead":
        return cls(
            id=machine.id,
            name=machine.name,
            is_local=False,
            status=service.machine_status(machine, is_busy=is_busy),
            last_seen_at=machine.last_seen_at,
            hardware=machine.hardware,
        )


class MachineCreate(ApiModel):
    name: Name


class MachineWithToken(ApiModel):
    machine: MachineRead
    token: str


class MachineList(ApiModel):
    items: list[MachineRead]
    total: int


class RemoteJobCreate(ApiModel):
    """Body of POST /api/lab/machines/{id}/jobs; `params` is checked per kind."""

    model_config = ConfigDict(extra="forbid")

    kind: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    params: dict[str, object]


class RemoteJobStarted(ApiModel):
    job_id: UUID


class RemoteDownloadRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    machine_id: UUID
    job_id: UUID
    repo_id: str
    revision: str
    path_name: str
    size_bytes: int
    # reported by the agent, not verified by the server (see the contract)
    sha256: str
    created_at: datetime


class RemoteDownloadList(ApiModel):
    items: list[RemoteDownloadRead]
    total: int


class TargetsQuery(ApiModel):
    model_config = ConfigDict(extra="ignore")

    job_type: JobType


class TargetRead(ApiModel):
    """One option of the machine picker (`contracts/P11.9.openapi.json`)."""

    model_config = ConfigDict(from_attributes=True)

    machine_id: UUID
    name: str
    kind: Literal["local", "agent", "runpod", "colab"]
    status: Literal["pending", "online", "busy", "offline"]
    can_run: bool
    blocked_reason: str | None
    cost_notice: bool
    hardware: dict[str, Any] | None = None


class TargetList(ApiModel):
    items: list[TargetRead]
    total: int


def downloads_page(rows: list[RemoteDownload], total: int) -> RemoteDownloadList:
    return RemoteDownloadList(
        items=[RemoteDownloadRead.model_validate(row) for row in rows], total=total
    )
