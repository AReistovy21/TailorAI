"""HTTP route of the job progress stream (Server-Sent Events)."""

import asyncio
import uuid
from collections.abc import Iterator
from time import sleep

from flask import Blueprint, Response, stream_with_context
from pydantic import BaseModel

from app.core.errors import NotFoundError
from app.core.schemas import parse_uuid
from app.db.suite import get_suite_session
from app.suite.access.decorators import current_suite_user, require_permission
from app.suite.jobs import service
from app.suite.jobs.models import Job
from app.suite.jobs.schemas import JobErrorEvent, JobStatusEvent

blueprint = Blueprint("suite_jobs", __name__, url_prefix="/api/suite")
JOBS_READ = "jobs:read"
POLL_SECONDS = 1.0
_NOT_FOUND = ("job_not_found", "Job not found")


@blueprint.get("/jobs/<jobId>/stream")
@require_permission(JOBS_READ)
async def stream_job(jobId: str) -> Response:  # noqa: N803  # matches the contract
    job_id = parse_uuid(jobId, "jobId")
    owner_id = current_suite_user().user_id
    job = await _load(owner_id, job_id)
    if job is None:
        raise NotFoundError(*_NOT_FOUND)
    return Response(
        stream_with_context(_events(owner_id, job_id, job)),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


async def _load(owner_id: uuid.UUID, job_id: uuid.UUID) -> Job | None:
    async with get_suite_session() as session:
        return await service.get_job(session, owner_id, job_id)


def _events(owner_id: uuid.UUID, job_id: uuid.UUID, job: Job | None) -> Iterator[str]:
    """'status' on connect and on each change, then one final event; then close."""
    # shortcut: polls the Suite DB every POLL_SECONDS; switch to Redis pub/sub when
    # job workers exist and many streams are open at once.
    last: JobStatusEvent | None = None
    while job is not None:
        status = JobStatusEvent.model_validate(job)
        if status != last:
            yield _sse("status", status)
            last = status
        final = service.final_event(job)
        if final is not None:
            yield _sse("done" if final.status == "succeeded" else "error", final)
            return
        sleep(POLL_SECONDS)
        # The view's event loop is gone once streaming starts: run each read in its own.
        job = asyncio.run(_load(owner_id, job_id))
    code, message = _NOT_FOUND
    yield _sse("error", JobErrorEvent(code=code, message=message))


def _sse(event: str, data: BaseModel) -> str:
    return f"event: {event}\ndata: {data.model_dump_json(by_alias=True)}\n\n"
