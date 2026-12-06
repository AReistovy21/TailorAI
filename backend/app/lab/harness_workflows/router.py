"""HTTP routes of harness workflows and runs (`contracts/P12.3.openapi.json`)."""

from pathlib import Path

from flask import (
    Blueprint,
    Response,
    current_app,
    jsonify,
    request,
    stream_with_context,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.lab.harness_workflows import runs, service
from app.lab.harness_workflows.schemas import (
    RunChange,
    RunChangeList,
    RunListQuery,
    WorkflowList,
    WorkflowRead,
    WorkflowResume,
    WorkflowRunCreate,
    WorkflowWrite,
)

blueprint = Blueprint(
    "lab_harness_workflows", __name__, url_prefix="/api/lab/harness/projects"
)


def _maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


def _data_dir() -> Path:
    data_dir: Path = current_app.extensions["lab_data_dir"]
    return data_dir


def _registry() -> runs.RunRegistry:
    registry: runs.RunRegistry = current_app.extensions["lab_workflow_runs"]
    return registry


def _json(body: object, status: int = 200) -> tuple[Response, int]:
    return jsonify(body.model_dump(by_alias=True, mode="json")), status  # type: ignore[attr-defined]


@blueprint.get("/<projectId>/workflows")
@require_login
async def list_workflows(projectId: str) -> tuple[Response, int]:  # noqa: N803  # matches contract
    page = parse_query(PageQuery, request.args)
    async with _maker()() as session:
        rows, total = await service.list_workflows(
            session,
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            page.limit,
            page.offset,
        )
    items = [WorkflowRead.model_validate(r) for r in rows]
    return _json(WorkflowList(items=items, total=total))


@blueprint.post("/<projectId>/workflows")
@require_login
async def create_workflow(projectId: str) -> tuple[Response, int]:  # noqa: N803  # matches contract
    data = parse(WorkflowWrite, request.get_json(silent=True), "body")
    async with _maker()() as session:
        row = await service.create_workflow(
            session, current_user().user_id, parse_uuid(projectId, "projectId"), data
        )
        return _json(WorkflowRead.model_validate(row), 201)


@blueprint.get("/<projectId>/workflows/<workflowId>")
@require_login
async def get_workflow(projectId: str, workflowId: str) -> tuple[Response, int]:  # noqa: N803  # matches contract
    async with _maker()() as session:
        row = await service.get_workflow(
            session,
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            parse_uuid(workflowId, "workflowId"),
        )
        return _json(WorkflowRead.model_validate(row))


@blueprint.put("/<projectId>/workflows/<workflowId>")
@require_login
async def replace_workflow(projectId: str, workflowId: str) -> tuple[Response, int]:  # noqa: N803  # matches contract
    data = parse(WorkflowWrite, request.get_json(silent=True), "body")
    async with _maker()() as session:
        row = await service.replace_workflow(
            session,
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            parse_uuid(workflowId, "workflowId"),
            data,
        )
        return _json(WorkflowRead.model_validate(row))


@blueprint.delete("/<projectId>/workflows/<workflowId>")
@require_login
async def delete_workflow(projectId: str, workflowId: str) -> tuple[str, int]:  # noqa: N803  # matches contract
    async with _maker()() as session:
        await service.delete_workflow(
            session,
            _data_dir(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            parse_uuid(workflowId, "workflowId"),
        )
    return "", 204


@blueprint.post("/<projectId>/workflows/<workflowId>/runs")
@require_login
async def start_run(projectId: str, workflowId: str) -> tuple[Response, int]:  # noqa: N803  # matches contract
    data = parse(WorkflowRunCreate, request.get_json(silent=True), "body")
    maker = _maker()
    async with get_core_session() as core_session, maker() as session:
        body = await runs.start_run(
            core_session,
            session,
            maker,
            current_app.extensions["jobs_runner"],
            _registry(),
            current_app.extensions["lab_workflow_runner_deps"],
            _data_dir(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            parse_uuid(workflowId, "workflowId"),
            data,
        )
    return _json(body, 202)


@blueprint.get("/<projectId>/workflow-runs")
@require_login
async def list_runs(projectId: str) -> tuple[Response, int]:  # noqa: N803  # matches contract
    query = parse_query(RunListQuery, request.args)
    async with _maker()() as session:
        body = await runs.list_runs(
            session,
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            query.workflow_id,
            query.limit,
            query.offset,
        )
    return _json(body)


@blueprint.get("/<projectId>/workflow-runs/<runId>")
@require_login
async def get_run(projectId: str, runId: str) -> tuple[Response, int]:  # noqa: N803  # matches contract
    async with _maker()() as session:
        body = await runs.get_run(
            session,
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            parse_uuid(runId, "runId"),
        )
    return _json(body)


@blueprint.get("/<projectId>/workflow-runs/<runId>/stream")
@require_login
async def stream_run(projectId: str, runId: str) -> Response:  # noqa: N803  # matches contract
    run_id = parse_uuid(runId, "runId")
    maker = _maker()
    async with maker() as session:
        path = await runs.stream_target(
            session,
            _data_dir(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            run_id,
        )
    return Response(
        stream_with_context(runs.follow(maker, run_id, path)),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


@blueprint.get("/<projectId>/workflow-runs/<runId>/changes")
@require_login
async def run_changes(projectId: str, runId: str) -> tuple[Response, int]:  # noqa: N803  # matches contract
    async with _maker()() as session:
        found = await runs.run_changes(
            session,
            _data_dir(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            parse_uuid(runId, "runId"),
        )
    items = [RunChange(path=c.path, status=c.status, diff=c.diff) for c in found]
    return _json(RunChangeList(items=items))


@blueprint.post("/<projectId>/workflow-runs/<runId>/resume")
@require_login
async def resume_run(projectId: str, runId: str) -> tuple[Response, int]:  # noqa: N803  # matches contract
    data = parse(WorkflowResume, request.get_json(silent=True), "body")
    async with _maker()() as session:
        body = await runs.resume_run(
            session,
            _registry(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            parse_uuid(runId, "runId"),
            data,
        )
    return _json(body)


@blueprint.post("/<projectId>/workflow-runs/<runId>/cancel")
@require_login
async def cancel_run(projectId: str, runId: str) -> tuple[Response, int]:  # noqa: N803  # matches contract
    async with get_core_session() as core_session, _maker()() as session:
        body = await runs.cancel_run(
            core_session,
            session,
            _registry(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            parse_uuid(runId, "runId"),
        )
    return _json(body)
