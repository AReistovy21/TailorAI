"""HTTP routes of the agent channel (`contracts/P11.2.openapi.json`).

Outside `/api/lab`: no login cookie and no CSRF, the machine token is the credential.
"""

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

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

blueprint = Blueprint("agent", __name__, url_prefix="/api/agent")
POLL_WAIT_SECONDS = 25.0


def _core_sessions() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] = current_app.extensions[
        "core_sessionmaker"
    ]
    return maker


def _dump(body: ApiModel) -> Response:
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.post("/hello")
@require_agent
async def hello() -> Response:
    data = parse(Hello, request.get_json(silent=True), "body")
    machine = current_machine()
    async with lab_sessions()() as session:
        await service.record_hello(
            session, machine, data.hardware.model_dump(by_alias=True)
        )
    return _dump(
        HelloReply(
            machine_id=machine.id, allowed_job_types=list(service.ALLOWED_JOB_TYPES)
        )
    )


@blueprint.post("/poll")
@require_agent
async def poll() -> Response:
    wait: float = current_app.extensions.get(
        "agent_poll_wait_seconds", POLL_WAIT_SECONDS
    )
    job = await service.wait_for_job(_core_sessions(), current_machine(), wait)
    if job is None:
        return _dump(PollReply(job=None))
    # shortcut: Core jobs have no params column yet; P11.3 adds them.
    agent_job = AgentJob.model_validate({"id": job.id, "type": job.kind, "params": {}})
    return _dump(PollReply(job=agent_job))


@blueprint.post("/jobs/<jobId>/log")
@require_agent
async def append_log(jobId: str) -> Response:  # noqa: N803  # matches the contract
    job_id = parse_uuid(jobId, "jobId")
    data = parse(LogBatch, request.get_json(silent=True), "body")
    async with _core_sessions()() as session:
        cancel = await service.append_log(
            session, current_machine(), job_id, data.lines
        )
    return _dump(LogReply(cancel_requested=cancel))


@blueprint.post("/jobs/<jobId>/result")
@require_agent
async def close_job(jobId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    job_id = parse_uuid(jobId, "jobId")
    data = parse(JobResult, request.get_json(silent=True), "body")
    async with _core_sessions()() as session:
        await service.close_job(session, current_machine(), job_id, data)
    return "", 204
