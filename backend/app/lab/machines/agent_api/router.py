"""HTTP routes of the agent channel (`contracts/P11.2.openapi.json`).

Outside `/api/lab`: no login cookie and no CSRF, the machine token is the credential.
"""

import threading

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import RequestValidationError
from app.core.jobs import remote
from app.core.jobs.models import Job
from app.core.schemas import ApiModel, parse, parse_uuid
from app.lab.machines.agent_api import service
from app.lab.machines.agent_api.guard import (
    current_machine,
    lab_sessions,
    require_agent,
)
from app.lab.machines.agent_api.schemas import (
    AgentJob,
    Hello,
    HelloReply,
    JobResult,
    LogBatch,
    LogReply,
    PollReply,
)
from app.lab.machines.agent_api.service import AgentMachine, PollLocks

blueprint = Blueprint("agent", __name__, url_prefix="/api/agent")
POLL_WAIT_SECONDS = 25.0
MAX_POLLS_IN_FLIGHT = 8
POLL_RETRY_AFTER_SECONDS = 5


def _core_sessions() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] = current_app.extensions[
        "core_sessionmaker"
    ]
    return maker


def _dump(body: ApiModel) -> Response:
    return jsonify(body.model_dump(by_alias=True, mode="json"))


def _body() -> object:
    try:
        return request.get_json(silent=True)
    except RecursionError:  # the JSON parser gives up on very deep nesting
        detail: list[dict[str, list[str | int] | str]] = [
            {"loc": ["body"], "msg": "JSON nests too deep"}
        ]
        raise RequestValidationError(detail) from None


def _poll_slots() -> threading.BoundedSemaphore:
    # One gunicorn worker (deploy/), so a per-process cap is the global cap.
    slots: threading.BoundedSemaphore = current_app.extensions.setdefault(
        "agent_poll_slots", threading.BoundedSemaphore(MAX_POLLS_IN_FLIGHT)
    )
    return slots


async def _wait_for_job(machine: AgentMachine) -> Job | None:
    locks: PollLocks = current_app.extensions["session_store"]
    if not service.try_lock_poll(locks, machine):
        return None  # another poll of this machine is already waiting
    wait: float = current_app.extensions.get(
        "agent_poll_wait_seconds", POLL_WAIT_SECONDS
    )
    try:
        return await service.wait_for_job(_core_sessions(), machine, wait)
    finally:
        service.unlock_poll(locks, machine)


@blueprint.post("/hello")
@require_agent
async def hello() -> Response:
    data = parse(Hello, _body(), "body")
    machine = current_machine()
    async with lab_sessions()() as session:
        await service.record_hello(
            session, machine, data.hardware.model_dump(by_alias=True)
        )
    async with _core_sessions()() as core:
        await service.fail_left_running(core, machine)
    return _dump(
        HelloReply(
            machine_id=machine.id, allowed_job_types=list(service.ALLOWED_JOB_TYPES)
        )
    )


@blueprint.post("/poll")
@require_agent
async def poll() -> Response:
    slots = _poll_slots()
    if not slots.acquire(blocking=False):
        busy = _dump(PollReply(job=None))
        busy.headers["Retry-After"] = str(POLL_RETRY_AFTER_SECONDS)
        return busy
    try:
        job = await _wait_for_job(current_machine())
    finally:
        slots.release()
    if job is None:
        return _dump(PollReply(job=None))
    agent_job = AgentJob.model_validate(
        {
            "id": job.id,
            "type": job.kind,
            "params": job.params,
            "timeout_seconds": remote.timeout_for(job.kind),
        }
    )
    return _dump(PollReply(job=agent_job))


@blueprint.post("/jobs/<jobId>/log")
@require_agent
async def append_log(jobId: str) -> Response:  # noqa: N803  # matches the contract
    job_id = parse_uuid(jobId, "jobId")
    data = parse(LogBatch, _body(), "body")
    async with _core_sessions()() as session:
        cancel = await service.append_log(
            session, current_machine(), job_id, data.lines
        )
    return _dump(LogReply(cancel_requested=cancel))


@blueprint.post("/jobs/<jobId>/result")
@require_agent
async def close_job(jobId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    job_id = parse_uuid(jobId, "jobId")
    data = parse(JobResult, _body(), "body")
    async with _core_sessions()() as core, lab_sessions()() as lab:
        await service.close_job(core, lab, current_machine(), job_id, data)
    return "", 204
