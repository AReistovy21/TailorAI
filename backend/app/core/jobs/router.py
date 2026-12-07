"""HTTP route of the job progress stream (Server-Sent Events)."""

import asyncio
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from time import sleep

from flask import Blueprint, Response, current_app, request, stream_with_context
from pydantic import BaseModel

from app.core.auth.guard import current_user, require_login
from app.core.errors import NotFoundError
from app.core.jobs import remote, service
from app.core.jobs.models import Job, JobLog
from app.core.jobs.runner import JobRunner
from app.core.jobs.schemas import (
    JobCreate,
    JobDetail,
    JobErrorEvent,
    JobLogEvent,
    JobRead,
    JobStatusEvent,
)
from app.core.schemas import parse, parse_uuid
from app.db.core import get_core_session

blueprint = Blueprint("jobs", __name__, url_prefix="/api/lab")
POLL_SECONDS = 1.0
_NOT_FOUND = ("job_not_found", "Job not found")


@blueprint.post("/jobs")
@require_login
async def start_job() -> tuple[Response, int]:
    data = parse(JobCreate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        job, handler = await service.create_job(
            session,
            current_user().user_id,
            data.kind,
            data.machine_id,
            current_app.extensions["lab_job_handlers"],
            current_app.extensions["jobs_machine_resolver"],
        )
    runner: JobRunner = current_app.extensions["jobs_runner"]
    runner.submit(handler, job.id, job.machine_id)
    return _job_response(job), 202


@blueprint.post("/jobs/<jobId>/cancel")
@require_login
async def cancel_job(jobId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    job_id = parse_uuid(jobId, "jobId")
    async with get_core_session() as session:
        job = await service.cancel_job(session, current_user().user_id, job_id)
    return _job_response(job), 202


def _job_response(job: Job) -> Response:
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    )


@blueprint.get("/jobs/<jobId>")
@require_login
async def get_job(jobId: str) -> Response:  # noqa: N803  # matches the contract
    job = await _load(current_user().user_id, parse_uuid(jobId, "jobId"))
    if job is None:
        raise NotFoundError(*_NOT_FOUND)
    return Response(
        JobDetail.from_job(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    )


@blueprint.get("/jobs/<jobId>/stream")
@require_login
async def stream_job(jobId: str) -> Response:  # noqa: N803  # matches the contract
    job_id = parse_uuid(jobId, "jobId")
    owner_id = current_user().user_id
    job = await _load(owner_id, job_id)
    if job is None:
        raise NotFoundError(*_NOT_FOUND)
    runner: JobRunner = current_app.extensions["jobs_runner"]
    return Response(
        stream_with_context(_events(owner_id, job_id, runner)),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


async def _load(owner_id: uuid.UUID, job_id: uuid.UUID) -> Job | None:
    async with get_core_session() as session:
        await remote.reap_remote(session, datetime.now(UTC))
        return await service.get_job(session, owner_id, job_id)


async def _poll(
    owner_id: uuid.UUID, job_id: uuid.UUID, runner: JobRunner, after: int
) -> tuple[Job | None, bool, list[JobLog]]:
    """The job, whether its handler is still live, and the log lines after `after`.

    The job is read before the logs, so a final job never hides a later line.
    """
    async with get_core_session() as session:
        job = await service.get_job(session, owner_id, job_id)
        live = runner.is_active(job_id)
        logs = await service.logs_after(session, job_id, after)
    return job, live, logs


def _events(owner_id: uuid.UUID, job_id: uuid.UUID, runner: JobRunner) -> Iterator[str]:
    """'status' on connect and on each change, 'log' lines, then one final event."""
    # shortcut: polls the Core DB every POLL_SECONDS; switch to Redis pub/sub when
    # job workers exist and many streams are open at once.
    last: JobStatusEvent | None = None
    last_seq = -1
    while True:
        # The view's event loop is gone once streaming starts: run each read in its own.
        job, live, logs = asyncio.run(_poll(owner_id, job_id, runner, last_seq))
        if job is None:
            break
        status = JobStatusEvent.model_validate(job)
        if status != last:
            yield _sse("status", status)
            last = status
        for log in logs:
            yield _sse("log", JobLogEvent.model_validate(log))
            last_seq = log.seq
        final = service.final_event(job)
        if final is not None and not live:
            yield _sse("done" if final.status == "succeeded" else "error", final)
            return
        sleep(POLL_SECONDS)
    code, message = _NOT_FOUND
    yield _sse("error", JobErrorEvent(code=code, message=message))


def _sse(event: str, data: BaseModel) -> str:
    return f"event: {event}\ndata: {data.model_dump_json(by_alias=True)}\n\n"
