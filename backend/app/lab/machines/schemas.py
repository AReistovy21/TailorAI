"""API shape of the machines list."""

from typing import Literal
from uuid import UUID

from app.core.schemas import ApiModel
from app.lab.hardware.schemas import HardwareRead
from app.lab.machines.service import Machine


class MachineRead(ApiModel):
    id: UUID
    name: str
    is_local: bool
    status: Literal["online"]
    hardware: HardwareRead

    @classmethod
    def from_domain(cls, machine: Machine) -> "MachineRead":
        return cls(
            id=machine.id,
            name=machine.name,
            is_local=machine.is_local,
            status="online",
            hardware=HardwareRead.from_domain(machine.hardware),
        )


class MachineList(ApiModel):
    items: list[MachineRead]
    total: int
