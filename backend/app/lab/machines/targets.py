"""Which machines can run a job type for the caller, and why not (P11.9)."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.hf_token.crypto import TokenCipher
from app.core.jobs import remote as remote_jobs
from app.lab.machines import service
from app.lab.machines.colab.oauth import service as colab_oauth
from app.lab.machines.models import RemoteMachine
from app.lab.machines.target import (
    COLAB_MACHINE_ID,
    LOCAL_MACHINE_ID,
    TARGET_JOB_TYPES,
    JobType,
    TargetKind,
)

BlockedReason = Literal["machine_offline", "job_type_not_supported"]


@dataclass(frozen=True)
class Target:
    machine_id: UUID
    name: str
    kind: TargetKind
    status: service.MachineStatus
    blocked_reason: BlockedReason | None = None
    cost_notice: bool = False

    @property
    def can_run(self) -> bool:
        return self.blocked_reason is None


def _agent(machine: RemoteMachine, busy: bool, job_type: JobType) -> Target:
    status = service.machine_status(machine, is_busy=busy)
    reason: BlockedReason | None = None
    if status in ("pending", "offline"):
        reason = "machine_offline"
    elif job_type not in TARGET_JOB_TYPES["agent"]:
        reason = "job_type_not_supported"
    return Target(machine.id, machine.name, "agent", status, reason)


async def list_targets(
    lab: async_sessionmaker[AsyncSession] | None,
    core: AsyncSession,
    cipher: TokenCipher | None,
    owner_id: UUID,
    job_type: JobType,
) -> list[Target]:
    """Local first, then the caller's machines, then Colab when it can run the job."""
    targets = [Target(LOCAL_MACHINE_ID, "This machine", "local", "online")]
    remote: list[RemoteMachine] = []
    if lab is not None:
        async with lab() as session:
            remote = await service.list_for_owner(session, owner_id)
    if remote:
        await remote_jobs.reap_remote(core, datetime.now(UTC))
        busy = await remote_jobs.running_machine_ids(core, owner_id)
        targets += [_agent(m, m.id in busy, job_type) for m in remote]
    if job_type in TARGET_JOB_TYPES["colab"] and await colab_oauth.is_colab_connected(
        core, cipher, owner_id
    ):
        targets.append(
            Target(
                COLAB_MACHINE_ID, "Google Colab", "colab", "online", cost_notice=True
            )
        )
    return targets
