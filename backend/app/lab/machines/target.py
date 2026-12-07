"""Which machine a job or a hardware read acts on."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.core.errors import NotFoundError
from app.core.jobs.models import COLAB_MACHINE_ID  # noqa: F401  (re-exported)

# Colab (COLAB_MACHINE_ID) is a virtual target of the connected user: no table.
LOCAL_MACHINE_ID = UUID("00000000-0000-0000-0000-000000000001")

TargetKind = Literal["local", "agent", "colab"]
JobType = Literal[
    "download", "quantization", "evaluation", "lora", "analysis", "harness_run"
]
# Job types each kind of target can run (`contracts/P11.9.openapi.json`).
TARGET_JOB_TYPES: dict[TargetKind, frozenset[JobType]] = {
    "local": frozenset(
        ("download", "quantization", "evaluation", "lora", "analysis", "harness_run")
    ),
    "agent": frozenset(("download",)),
    "colab": frozenset(("quantization",)),
}


@dataclass(frozen=True)
class MachineTarget:
    id: UUID
    is_local: bool
    # "agent": a remote machine reached through its agent (P11.3)
    kind: TargetKind = "local"


def resolve_machine_target(machine_id: UUID | None) -> MachineTarget:
    """`None` means the local machine; remote machines arrive with P11."""
    if machine_id is None or machine_id == LOCAL_MACHINE_ID:
        return MachineTarget(id=LOCAL_MACHINE_ID, is_local=True)
    raise NotFoundError("machine_not_found", "Machine not found.")
