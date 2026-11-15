"""Reading Suite jobs, always scoped to their owner."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.suite.jobs.models import Job, JobStatus
from app.suite.jobs.schemas import JobDoneEvent, JobErrorEvent


async def get_job(
    session: AsyncSession, owner_id: uuid.UUID, job_id: uuid.UUID
) -> Job | None:
    """The job if it exists and belongs to `owner_id`, else None."""
    return await session.scalar(
        select(Job).where(Job.id == job_id, Job.owner_id == owner_id)
    )


def final_event(job: Job) -> JobDoneEvent | JobErrorEvent | None:
    """The closing event of a finished job, or None while it still runs."""
    if job.status == JobStatus.SUCCEEDED:
        return JobDoneEvent(message=job.message)
    if job.status == JobStatus.FAILED:
        return JobErrorEvent(
            code=job.error_code or "job_failed",
            message=job.message or "The job failed",
        )
    return None
