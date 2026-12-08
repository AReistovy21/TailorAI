"""Jobs run by a remote agent (P11.2): hand out, log, close and reap them.

Plain ids and kinds only: Core never knows what a machine is (that lives in Lab).
"""

import uuid
from collections.abc import Collection
from datetime import datetime, timedelta

from sqlalchemy import case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.core.jobs.models import (
    COLAB_MACHINE_ID,
    LOCAL_MACHINE_ID,
    Job,
    JobLog,
    JobStatus,
)

DEFAULT_TIMEOUT_SECONDS = 3600
TIMEOUT_SECONDS: dict[str, int] = {
    "echo": 60,
    "hardware_probe": 60,
    "model_download": 3 * 3600,
}
HEARTBEAT_LOST = timedelta(seconds=60)
TIMEOUT_GRACE_SECONDS = 30  # the agent kills at the limit; leave it time to report
MAX_LINES_PER_JOB = 20_000
MAX_QUEUED_PER_MACHINE = 20
LINE_MAX = 16000  # same cut as the local job runner
MESSAGE_MAX = 500


def _no_nul[T](value: T) -> T:
    """PostgreSQL text and JSONB refuse NUL characters: drop them, also nested."""
    if isinstance(value, str):
        return value.replace("\x00", "")  # type: ignore[return-value]  # same type
    if isinstance(value, dict):
        return {_no_nul(k): _no_nul(v) for k, v in value.items()}  # type: ignore[return-value]  # same type
    if isinstance(value, list):
        return [_no_nul(v) for v in value]  # type: ignore[return-value]  # same type
    return value


def timeout_for(kind: str) -> int:
    """Seconds a remote job of `kind` may run."""
    return TIMEOUT_SECONDS.get(kind, DEFAULT_TIMEOUT_SECONDS)


async def create_remote_job(
    session: AsyncSession,
    owner_id: uuid.UUID,
    machine_id: uuid.UUID,
    kind: str,
    params: dict[str, object],
) -> uuid.UUID:
    """Queue a job for a remote machine's agent; returns its id. At most
    MAX_QUEUED_PER_MACHINE jobs of an owner wait on one machine (409 beyond)."""
    # shortcut: count then insert is not atomic, two parallel starts can pass the cap
    # by one; lock the machine's rows if that ever matters.
    queued = await session.scalar(
        select(func.count())
        .select_from(Job)
        .where(
            Job.owner_id == owner_id,
            Job.machine_id == machine_id,
            Job.status == JobStatus.QUEUED,
        )
    )
    if (queued or 0) >= MAX_QUEUED_PER_MACHINE:
        raise ConflictError(
            "too_many_jobs", "This machine already has 20 jobs waiting."
        )
    job = Job(
        owner_id=owner_id, kind=kind, machine_id=machine_id, params=_no_nul(params)
    )
    session.add(job)
    await session.commit()
    return job.id


async def claim_next(
    session: AsyncSession,
    owner_id: uuid.UUID,
    machine_id: uuid.UUID,
    kinds: Collection[str],
    now: datetime,
) -> Job | None:
    """The oldest queued job of the machine among `kinds`, now running."""
    job = await session.scalar(
        select(Job)
        .where(
            Job.owner_id == owner_id,
            Job.machine_id == machine_id,
            Job.status == JobStatus.QUEUED,
            Job.kind.in_(kinds),
        )
        .order_by(Job.created_at, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if job is not None:
        job.status = JobStatus.RUNNING
        job.started_at = job.heartbeat_at = now
    await session.commit()
    return job


async def _handed_out(
    session: AsyncSession, owner_id: uuid.UUID, machine_id: uuid.UUID, job_id: uuid.UUID
) -> Job:
    """The machine's job once handed out, locked; any other job is 404."""
    job = await session.scalar(
        select(Job)
        .where(
            Job.id == job_id,
            Job.owner_id == owner_id,
            Job.machine_id == machine_id,
            Job.started_at.is_not(None),
        )
        .with_for_update()
    )
    if job is None:
        raise NotFoundError("job_not_found", "Job not found.")
    return job


async def handed_out_job(
    session: AsyncSession, owner_id: uuid.UUID, machine_id: uuid.UUID, job_id: uuid.UUID
) -> Job:
    """The machine's handed-out job, locked until the session commits; else 404."""
    return await _handed_out(session, owner_id, machine_id, job_id)


async def _append(session: AsyncSession, job_id: uuid.UUID, lines: list[str]) -> None:
    last = await session.scalar(
        select(func.max(JobLog.seq)).where(JobLog.job_id == job_id)
    )
    start = 0 if last is None else last + 1
    room = max(MAX_LINES_PER_JOB - start, 0)
    session.add_all(
        JobLog(job_id=job_id, seq=start + i, line=_no_nul(line)[:LINE_MAX])
        for i, line in enumerate(lines[:room])
    )


async def append_remote_log(
    session: AsyncSession,
    owner_id: uuid.UUID,
    machine_id: uuid.UUID,
    job_id: uuid.UUID,
    lines: list[str],
    now: datetime,
) -> bool:
    """Store lines while the job runs; True when the agent must stop the job."""
    job = await _handed_out(session, owner_id, machine_id, job_id)
    if job.status != JobStatus.RUNNING:
        await session.commit()
        return True
    await _append(session, job.id, lines)
    job.heartbeat_at = now
    await session.commit()
    return False


async def close_remote_job(
    session: AsyncSession,
    owner_id: uuid.UUID,
    machine_id: uuid.UUID,
    job_id: uuid.UUID,
    status: JobStatus,
    error: tuple[str, str] | None,
    output: dict[str, object] | None,
) -> None:
    """Give a running job its final status; a closed one is 409."""
    job = await _handed_out(session, owner_id, machine_id, job_id)
    if job.status != JobStatus.RUNNING:
        raise ConflictError("job_already_closed", "The job is already closed.")
    job.status = status
    job.output = _no_nul(output)
    job.bytes_per_second = job.eta_seconds = None
    if status == JobStatus.SUCCEEDED:
        job.progress = 100
    if error is not None:
        job.error_code, job.message = error[0], _no_nul(error[1])[:MESSAGE_MAX]
    elif status == JobStatus.FAILED:
        job.error_code, job.message = "job_failed", "The job failed"
    await session.commit()


async def fail_running(
    session: AsyncSession,
    owner_id: uuid.UUID,
    machine_id: uuid.UUID,
    code: str,
    message: str,
) -> None:
    """Fail every running job of the machine (its agent started again)."""
    await session.execute(
        update(Job)
        .where(
            Job.owner_id == owner_id,
            Job.machine_id == machine_id,
            Job.status == JobStatus.RUNNING,
        )
        .values(status=JobStatus.FAILED, error_code=code, message=message)
    )
    await session.commit()


async def running_machine_ids(
    session: AsyncSession, owner_id: uuid.UUID
) -> set[uuid.UUID]:
    """Machines of the owner with a running job."""
    rows = await session.scalars(
        select(Job.machine_id)
        .where(Job.owner_id == owner_id, Job.status == JobStatus.RUNNING)
        .distinct()
    )
    return set(rows)


async def reap_remote(session: AsyncSession, now: datetime) -> None:
    """Fail running remote jobs whose agent went silent or that ran too long."""
    limit = case(TIMEOUT_SECONDS, value=Job.kind, else_=DEFAULT_TIMEOUT_SECONDS)
    # Rows from before heartbeats existed fall back to their own timestamps.
    heartbeat = func.coalesce(Job.heartbeat_at, Job.updated_at)
    started = func.coalesce(Job.started_at, Job.created_at)
    is_lost = heartbeat < now - HEARTBEAT_LOST
    allowed = limit + TIMEOUT_GRACE_SECONDS
    is_late = started + func.make_interval(0, 0, 0, 0, 0, 0, allowed) < now
    await session.execute(
        update(Job)
        .where(
            Job.machine_id.not_in((LOCAL_MACHINE_ID, COLAB_MACHINE_ID)),
            Job.status == JobStatus.RUNNING,
            is_lost | is_late,
        )
        .values(
            status=JobStatus.FAILED,
            error_code=case((is_lost, "agent_lost"), else_="job_timeout"),
            message=case(
                (is_lost, "The machine's agent stopped answering."),
                else_="The job ran past its time limit.",
            ),
            bytes_per_second=None,
            eta_seconds=None,
        )
    )
    await session.commit()
