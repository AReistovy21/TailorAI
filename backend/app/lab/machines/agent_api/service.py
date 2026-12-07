"""Agent channel: identify the agent, hand out its jobs, take logs and results.

The machine lives in the Lab database, its jobs in the Core one (`app.core.jobs`):
each function takes the session of one database only.
"""

import asyncio
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import ConflictError, DomainError, NotFoundError
from app.core.jobs.models import Job, JobLog, JobStatus
from app.lab.machines import service as machines_service
from app.lab.machines.agent_api.schemas import JobResult, JobType
from app.lab.machines.models import RemoteMachine

ALLOWED_JOB_TYPES: tuple[JobType, ...] = ("hardware_probe", "echo")
MAX_LOG_LINES = 500
MAX_LOG_BYTES = 64 * 1024
LINE_MAX = 16000  # same cut as the local job runner
MESSAGE_MAX = 500
POLL_STEP_SECONDS = 1.0


class PayloadTooLargeError(DomainError):
    status = 413


@dataclass(frozen=True)
class AgentMachine:
    """The machine an agent token belongs to."""

    id: UUID
    owner_id: UUID


async def authenticate(session: AsyncSession, token: str) -> AgentMachine | None:
    """The machine of `token`, marked as seen now; None when no machine has it."""
    machine = await machines_service.get_by_token(session, token)
    if machine is None or not machines_service.token_matches(token, machine.token_hash):
        return None
    machine.last_seen_at = datetime.now(UTC)
    await session.commit()
    return AgentMachine(machine.id, machine.owner_id)


async def record_hello(
    session: AsyncSession, machine: AgentMachine, hardware: dict[str, object]
) -> None:
    """Store the hardware the agent reports."""
    await session.execute(
        update(RemoteMachine)
        .where(
            RemoteMachine.id == machine.id,
            RemoteMachine.owner_id == machine.owner_id,
        )
        .values(hardware=hardware)
    )
    await session.commit()


async def _claim(session: AsyncSession, machine: AgentMachine) -> Job | None:
    job = await session.scalar(
        select(Job)
        .where(
            Job.machine_id == machine.id,
            Job.owner_id == machine.owner_id,
            Job.status == JobStatus.QUEUED,
            Job.kind.in_(ALLOWED_JOB_TYPES),
        )
        .order_by(Job.created_at, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if job is not None:
        job.status = JobStatus.RUNNING
    await session.commit()
    return job


async def wait_for_job(
    sessions: async_sessionmaker[AsyncSession],
    machine: AgentMachine,
    wait_seconds: float,
) -> Job | None:
    """The oldest queued job of the machine, now running; None after `wait_seconds`."""
    deadline = time.monotonic() + wait_seconds
    while True:
        async with sessions() as session:
            job = await _claim(session, machine)
        left = deadline - time.monotonic()
        if job is not None or left <= 0:
            return job
        await asyncio.sleep(min(POLL_STEP_SECONDS, left))


async def _dispatched_job(
    session: AsyncSession, machine: AgentMachine, job_id: UUID
) -> Job:
    """The machine's job once handed out, locked; another machine's job is 404."""
    job = await session.scalar(
        select(Job)
        .where(
            Job.id == job_id,
            Job.machine_id == machine.id,
            Job.owner_id == machine.owner_id,
            Job.status != JobStatus.QUEUED,
        )
        .with_for_update()
    )
    if job is None:
        raise NotFoundError("job_not_found", "Job not found.")
    return job


def check_log_size(lines: list[str]) -> None:
    """At most 500 lines and 64 KB per batch."""
    size = sum(len(line.encode()) for line in lines)
    if len(lines) > MAX_LOG_LINES or size > MAX_LOG_BYTES:
        raise PayloadTooLargeError(
            "log_too_large", "At most 500 lines or 64 KB per request."
        )


async def _append(session: AsyncSession, job_id: UUID, lines: list[str]) -> None:
    last = await session.scalar(
        select(func.max(JobLog.seq)).where(JobLog.job_id == job_id)
    )
    start = -1 if last is None else last
    session.add_all(
        JobLog(job_id=job_id, seq=start + 1 + i, line=line[:LINE_MAX])
        for i, line in enumerate(lines)
    )


async def append_log(
    session: AsyncSession, machine: AgentMachine, job_id: UUID, lines: list[str]
) -> bool:
    """Append lines to the Core job log; True when the user asked to cancel."""
    check_log_size(lines)
    job = await _dispatched_job(session, machine, job_id)
    await _append(session, job.id, lines)
    is_cancelled = job.status == JobStatus.CANCELLED
    await session.commit()
    return is_cancelled


async def close_job(
    session: AsyncSession, machine: AgentMachine, job_id: UUID, result: JobResult
) -> None:
    """Give a running job its final status; a closed (or cancelled) job is 409."""
    job = await _dispatched_job(session, machine, job_id)
    if job.status != JobStatus.RUNNING:
        raise ConflictError("job_already_closed", "The job is already closed.")
    job.status = JobStatus(result.status)
    job.bytes_per_second = job.eta_seconds = None
    if result.status == "succeeded":
        job.progress = 100
    if result.error is not None:
        job.error_code = result.error.code
        job.message = result.error.message[:MESSAGE_MAX]
    elif result.status == "failed":
        job.error_code, job.message = "job_failed", "The job failed"
    if result.output is not None:
        # shortcut: no output column on Core jobs, so the output is the last log
        # line; P11.3 routes it to the feature that started the job.
        await _append(session, job.id, ["result: " + json.dumps(result.output)])
    await session.commit()


async def busy_machine_ids(session: AsyncSession, owner_id: UUID) -> set[UUID]:
    """Machines of the owner that are running a job (Core database)."""
    rows = await session.scalars(
        select(Job.machine_id)
        .where(Job.owner_id == owner_id, Job.status == JobStatus.RUNNING)
        .distinct()
    )
    return set(rows)
