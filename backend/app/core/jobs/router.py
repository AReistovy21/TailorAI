"""HTTP route of the job progress stream (Server-Sent Events)."""

import asyncio
import uuid
from collections.abc import Iterator
from time import sleep

from flask import Blueprint, Response, stream_with_context
from pydantic import BaseModel

from app.core.auth.guard import current_user, require_login
from app.core.errors import NotFoundError
from app.core.jobs import service
from app.core.jobs.models import Job
from app.core.jobs.schemas import JobErrorEvent, JobStatusEvent
from app.core.schemas import parse_uuid
from app.db.core import get_core_session

blueprint = Blueprint("jobs", __name__, url_prefix="/api/lab")
POLL_SECONDS = 1.0
_NOT_FOUND = ("job_not_found", "Job not found")


@blueprint.get("/jobs/<jobId>/stream")
@require_login
async def stream_job(jobId: str) -> Response:  # noqa: N803  # matches the contract
    job_id = parse_uuid(jobId, "jobId")
    owner_id = current_user().user_id
    job = await _load(owner_id, job_id)
    if job is None:
        raise NotFoundError(*_NOT_FOUND)
    return Response(
        stream_with_context(_events(owner_id, job_id, job)),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


async def _load(owner_id: uuid.UUID, job_id: uuid.UUID) -> Job | None:
    async with get_core_session() as session:
        return await service.get_job(session, owner_id, job_id)


def _events(owner_id: uuid.UUID, job_id: uuid.UUID, job: Job | None) -> Iterator[str]:
    """'status' on connect and on each change, then one final event; then close."""
    # shortcut: polls the Core DB every POLL_SECONDS; switch to Redis pub/sub when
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
