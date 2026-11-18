"""Machines use case: in P1 the only machine is this one."""

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from app.lab.hardware import service as hardware_service
from app.lab.hardware.domain import Hardware
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore
from app.lab.machines.target import LOCAL_MACHINE_ID


@dataclass(frozen=True)
class Machine:
    id: UUID
    name: str
    is_local: bool
    status: str
    hardware: Hardware


def list_machines(
    probe: HardwareProbe, store: ProfileStore, table: Mapping[str, float]
) -> list[Machine]:
    hardware = hardware_service.get_hardware(probe, store, table)
    return [Machine(LOCAL_MACHINE_ID, "This machine", True, "online", hardware)]
