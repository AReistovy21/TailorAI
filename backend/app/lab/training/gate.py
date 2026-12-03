"""Training gate (decision D4): can this machine train with this method?"""

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from app.lab.hardware import service as hardware_service
from app.lab.hardware.domain import Hardware
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore
from app.lab.machines.target import resolve_machine_target
from app.lab.training.schemas import TrainingGateRead


@dataclass(frozen=True)
class Requirement:
    vram_gb: float
    apple_unified_gb: float


# D4: a new training method is a new row here.
# shortcut: the NVIDIA compute capability (>= 7.5) is not checked, the hardware
# profile does not carry it; add it to Gpu and a column here when it does.
REQUIREMENTS: dict[str, Requirement] = {
    "qlora": Requirement(vram_gb=6, apple_unified_gb=16),
    "lora16": Requirement(vram_gb=12, apple_unified_gb=16),
}


def _available_gb(hardware: Hardware) -> tuple[float | None, bool]:
    """Free memory in GB and whether it is Apple unified memory."""
    if hardware.gpus:
        return max(g.vram_free_mb for g in hardware.gpus) / 1024, False
    if hardware.os == "Darwin":
        return hardware.ram_total_bytes / 1024**3, True
    return None, False


def evaluate(hardware: Hardware, method: str) -> TrainingGateRead:
    need = REQUIREMENTS[method]
    free, apple = _available_gb(hardware)
    required = need.apple_unified_gb if apple else need.vram_gb
    if free is None:
        reason = (
            "No supported GPU found: training needs an NVIDIA GPU or Apple Silicon."
        )
    elif free < required:
        kind = "unified memory" if apple else "free VRAM"
        reason = f"{method} needs at least {required:g} GB {kind}; {free:.1f} GB found."
    else:
        reason = None
    return TrainingGateRead(
        method=method,
        allowed=reason is None,
        required_vram_gb=required,
        free_vram_gb=free,
        reason=reason,
    )


def training_gate(
    probe: HardwareProbe,
    store: ProfileStore,
    table: Mapping[str, float],
    method: str,
    machine_id: UUID | None,
) -> TrainingGateRead:
    resolve_machine_target(machine_id)  # raises machine_not_found
    return evaluate(hardware_service.get_hardware(probe, store, table), method)
