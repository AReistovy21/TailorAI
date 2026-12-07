"""Agent channel: identify the agent, hand out its jobs, take logs and results.

The machine lives in the Lab database; its jobs are Core jobs, reached only
through `app.core.jobs.remote`. Each function takes the session of one database.
"""

import asyncio
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import ConflictError, DomainError
from app.core.jobs import remote
from app.core.jobs.models import Job, JobStatus
from app.lab.machines import service as machines_service
from app.lab.machines.agent_api.schemas import (
    DownloadOutput,
    JobError,
    JobResult,
    JobType,
)
from app.lab.machines.models import RemoteDownload, RemoteMachine

ALLOWED_JOB_TYPES: tuple[JobType, ...] = ("hardware_probe", "echo", "model_download")
MAX_LOG_LINES = 500
MAX_LOG_BYTES = 64 * 1024
POLL_STEP_SECONDS = 2.0
POLL_LOCK_SECONDS = 30
SEEN_EVERY = timedelta(seconds=15)


class PayloadTooLargeError(DomainError):
    status = 413


class PollLocks(Protocol):
    """The Redis calls a poll lock needs."""

    def incr(self, key: str, ttl_seconds: int) -> int: ...

    def delete(self, *keys: str) -> None: ...


@dataclass(frozen=True)
class AgentMachine:
    """The machine an agent token belongs to."""

    id: UUID
    owner_id: UUID


async def authenticate(session: AsyncSession, token: str) -> AgentMachine | None:
    """The machine of `token`; None when no machine has it."""
    machine = await machines_service.get_by_token(session, token)
    if machine is None or not machines_service.token_matches(token, machine.token_hash):
        return None
    now = datetime.now(UTC)
    # One write per 15 s is enough for a 60 s online window.
    if machine.last_seen_at is None or now - machine.last_seen_at > SEEN_EVERY:
        machine.last_seen_at = now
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


async def fail_left_running(session: AsyncSession, machine: AgentMachine) -> None:
    """A new hello means the previous agent is gone: its running jobs failed."""
    await remote.fail_running(
        session,
        machine.owner_id,
        machine.id,
        "agent_restarted",
        "The machine's agent restarted during the job.",
    )


def try_lock_poll(locks: PollLocks, machine: AgentMachine) -> bool:
    """True for the only poll of the machine; the lock expires by itself."""
    return locks.incr(f"agent_poll:{machine.id}", POLL_LOCK_SECONDS) == 1


def unlock_poll(locks: PollLocks, machine: AgentMachine) -> None:
    locks.delete(f"agent_poll:{machine.id}")


async def wait_for_job(
    sessions: async_sessionmaker[AsyncSession],
    machine: AgentMachine,
    wait_seconds: float,
) -> Job | None:
    """The oldest queued job of the machine, now running; None after `wait_seconds`.

    The session is closed between checks, so a waiting poll holds no connection.
    """
    deadline = time.monotonic() + wait_seconds
    async with sessions() as session:
        await remote.reap_remote(session, datetime.now(UTC))
    while True:
        async with sessions() as session:
            job = await remote.claim_next(
                session,
                machine.owner_id,
                machine.id,
                ALLOWED_JOB_TYPES,
                datetime.now(UTC),
            )
        left = deadline - time.monotonic()
        if job is not None or left <= 0:
            return job
        await asyncio.sleep(min(POLL_STEP_SECONDS, left))


def check_log_size(lines: list[str]) -> None:
    """At most 500 lines and 64 KB per batch."""
    size = sum(len(line.encode()) for line in lines)
    if len(lines) > MAX_LOG_LINES or size > MAX_LOG_BYTES:
        raise PayloadTooLargeError(
            "log_too_large", "At most 500 lines or 64 KB per request."
        )


async def append_log(
    session: AsyncSession, machine: AgentMachine, job_id: UUID, lines: list[str]
) -> bool:
    """Append lines to the Core job log; True when the agent must stop the job."""
    check_log_size(lines)
    return await remote.append_remote_log(
        session, machine.owner_id, machine.id, job_id, lines, datetime.now(UTC)
    )


async def close_job(
    core: AsyncSession,
    lab: AsyncSession,
    machine: AgentMachine,
    job_id: UUID,
    result: JobResult,
) -> None:
    """Give a running job its final status; a closed (or cancelled) job is 409.

    A finished `model_download` is recorded in the Lab database; a bad output fails
    the job instead. The record is committed only once the Core job is closed.
    """
    job = await remote.handed_out_job(core, machine.owner_id, machine.id, job_id)
    if job.status != JobStatus.RUNNING:  # before a second row is staged
        raise ConflictError("job_already_closed", "The job is already closed.")
    download = None
    if job.kind == "model_download" and result.status == "succeeded":
        download = _download_of(job, machine, result.output)
        if download is None:
            result = JobResult(
                status="failed",
                error=JobError(
                    code="invalid_job_output",
                    message="The agent reported a download result that is not valid.",
                ),
            )
        else:
            await machines_service.add_download(lab, download)
    error = None if result.error is None else (result.error.code, result.error.message)
    await remote.close_remote_job(
        core,
        machine.owner_id,
        machine.id,
        job_id,
        JobStatus(result.status),
        error,
        result.output,
    )
    if download is not None:
        await lab.commit()


def _download_of(
    job: Job, machine: AgentMachine, output: dict[str, object] | None
) -> RemoteDownload | None:
    """The record of a finished download, or None when its output does not fit."""
    try:
        measured = DownloadOutput.model_validate(output)
    except ValidationError:
        return None
    params = job.params
    repo_id, revision = params.get("repoId"), params.get("revision")
    folder, filename = params.get("targetDirName"), params.get("filename")
    if not (isinstance(repo_id, str) and isinstance(revision, str)):
        return None
    if not isinstance(folder, str):
        return None
    # Only the path the server asked for: never a name the agent made up.
    expected = folder if filename is None else f"{folder}/{filename}"
    if measured.path_name != expected:
        return None
    return RemoteDownload(
        owner_id=machine.owner_id,
        machine_id=machine.id,
        job_id=job.id,
        repo_id=repo_id,
        revision=revision,
        path_name=measured.path_name,
        size_bytes=measured.size,
        sha256=measured.sha256,
    )
