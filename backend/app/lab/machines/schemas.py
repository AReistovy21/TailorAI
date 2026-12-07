"""API shape of the machines list."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import StringConstraints

from app.core.schemas import ApiModel
from app.lab.hardware.schemas import HardwareRead
from app.lab.machines import service
from app.lab.machines.models import RemoteMachine
from app.lab.machines.service import Machine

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
