"""Reading jobs, always scoped to their owner."""

import uuid
from collections.abc import Callable, Collection, Mapping
from typing import Protocol

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.jobs.models import Job, JobLog, JobStatus
from app.core.jobs.runner import JobHandler
from app.core.jobs.schemas import JobDoneEvent, JobErrorEvent


class _Target(Protocol):
    """What the start service needs of a resolved machine."""

    @property
    def id(self) -> uuid.UUID: ...


async def get_job(
    session: AsyncSession, owner_id: uuid.UUID, job_id: uuid.UUID
) -> Job | None:
    """The job if it exists and belongs to `owner_id`, else None."""
    return await session.scalar(
        select(Job).where(Job.id == job_id, Job.owner_id == owner_id)
    )


async def get_jobs(
    session: AsyncSession, owner_id: uuid.UUID, ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, Job]:
    """The owner's jobs among `ids`, by id; jobs of other owners are left out."""
    rows = await session.scalars(
        select(Job).where(Job.owner_id == owner_id, Job.id.in_(ids))
    )
    return {job.id: job for job in rows}


async def list_jobs(
    session: AsyncSession,
    owner_id: uuid.UUID,
    kind: str,
    status: JobStatus,
    limit: int,
    offset: int,
) -> tuple[list[Job], int]:
    """A page of the owner's jobs of a kind and status, newest first, and the total."""
    match = (Job.owner_id == owner_id, Job.kind == kind, Job.status == status)
    total = await session.scalar(select(func.count()).select_from(Job).where(*match))
    rows = await session.scalars(
        select(Job)
        .where(*match)
        .order_by(Job.created_at.desc(), Job.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def logs_after(
    session: AsyncSession, job_id: uuid.UUID, seq: int
) -> list[JobLog]:
    """Log lines of a job with a `seq` greater than `seq`, in order."""
    result = await session.scalars(
        select(JobLog)
        .where(JobLog.job_id == job_id, JobLog.seq > seq)
        .order_by(JobLog.seq)
    )
    return list(result)


async def create_job(
    session: AsyncSession,
    owner_id: uuid.UUID,
    kind: str,
    machine_id: uuid.UUID | None,
    handlers: Mapping[str, JobHandler],
    resolve_machine: Callable[[uuid.UUID | None], _Target],
) -> tuple[Job, JobHandler]:
    """Store a queued job of a registered kind on an existing machine."""
    handler = handlers.get(kind)
    if handler is None:
        raise UnprocessableError("unknown_job_kind", "Unknown job kind.")
    job = Job(owner_id=owner_id, kind=kind, machine_id=resolve_machine(machine_id).id)
    session.add(job)
    await session.commit()
    return job, handler


async def cancel_job(
    session: AsyncSession, owner_id: uuid.UUID, job_id: uuid.UUID
) -> Job:
    """Mark a live job cancelled; the handler stops by itself."""
    job = await get_job(session, owner_id, job_id)
    if job is None:
        raise NotFoundError("job_not_found", "Job not found")
    result = await session.execute(
        update(Job)
        .where(Job.id == job_id, Job.status.in_((JobStatus.QUEUED, JobStatus.RUNNING)))
        .values(status=JobStatus.CANCELLED)
    )
    if result.rowcount != 1:  # type: ignore[attr-defined]
        raise ConflictError("job_already_finished", "The job already finished.")
    await session.commit()
    await session.refresh(job)
    return job


def final_event(job: Job) -> JobDoneEvent | JobErrorEvent | None:
    """The closing event of a finished job, or None while it still runs."""
    if job.status == JobStatus.SUCCEEDED:
        return JobDoneEvent(message=job.message)
    if job.status == JobStatus.CANCELLED:
        return JobErrorEvent(code="job_cancelled", message="The job was cancelled")
    if job.status == JobStatus.FAILED:
        return JobErrorEvent(
            code=job.error_code or "job_failed",
            message=job.message or "The job failed",
        )
    return None
