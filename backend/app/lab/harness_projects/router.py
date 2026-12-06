"""HTTP routes of harness projects (`contracts/P12.1.openapi.json`)."""

from pathlib import Path
from uuid import UUID

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.lab.downloads import service as downloads
from app.lab.downloads.store import DownloadStore
from app.lab.harness_projects import service
from app.lab.harness_projects.models import HarnessProject
from app.lab.harness_projects.schemas import (
    AreaQuery,
    ContentQuery,
    FileContent,
    FileEntry,
    FileList,
    ProjectCreate,
    ProjectList,
    ProjectRead,
    ProjectUpdate,
)
from app.lab.harness_workflows.service import require_no_live_run_in_project

blueprint = Blueprint(
    "lab_harness_projects", __name__, url_prefix="/api/lab/harness/projects"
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


def _download_check(owner_id: UUID) -> service.DownloadCheck:
    store = DownloadStore(_data_dir())

    async def exists(download_id: UUID) -> bool:
        async with get_core_session() as core:
            return await downloads.download_exists(core, store, owner_id, download_id)

    return exists


def _json(project: HarnessProject) -> Response:
    body = ProjectRead.model_validate(project)
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.post("")
@require_login
async def create_project() -> tuple[Response, int]:
    data = parse(ProjectCreate, request.get_json(silent=True), "body")
    async with _maker()() as session:
        project = await service.create_project(
            session,
            _data_dir(),
            current_user().user_id,
            data,
            _download_check(current_user().user_id),
        )
        return _json(project), 201


@blueprint.get("")
@require_login
async def list_projects() -> Response:
    page = parse_query(PageQuery, request.args)
    async with _maker()() as session:
        rows, total = await service.list_projects(
            session, current_user().user_id, page.limit, page.offset
        )
    body = ProjectList(items=[ProjectRead.model_validate(r) for r in rows], total=total)
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/<projectId>")
@require_login
async def get_project(projectId: str) -> Response:  # noqa: N803  # matches the contract
    async with _maker()() as session:
        project = await service.get_project(
            session, current_user().user_id, parse_uuid(projectId, "projectId")
        )
        return _json(project)


@blueprint.patch("/<projectId>")
@require_login
async def update_project(projectId: str) -> Response:  # noqa: N803  # matches the contract
    data = parse(ProjectUpdate, request.get_json(silent=True), "body")
    async with _maker()() as session:
        project = await service.update_project(
            session,
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            {field: getattr(data, field) for field in data.model_fields_set},
            _download_check(current_user().user_id),
        )
        return _json(project)


@blueprint.delete("/<projectId>")
@require_login
async def delete_project(projectId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    owner_id, project_id = current_user().user_id, parse_uuid(projectId, "projectId")
    async with _maker()() as session:
        await service.get_project(session, owner_id, project_id)  # 404 before 409
        await require_no_live_run_in_project(session, project_id)
        await service.delete_project(session, _data_dir(), owner_id, project_id)
    return "", 204


@blueprint.get("/<projectId>/files")
@require_login
async def list_files(projectId: str) -> Response:  # noqa: N803  # matches the contract
    query = parse_query(AreaQuery, request.args)
    async with _maker()() as session:
        items, truncated = await service.list_files(
            session,
            _data_dir(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            query.area,
        )
    body = FileList(
        area=query.area,
        items=[FileEntry(path=p, is_dir=d, size=s) for p, d, s in items],
        truncated=truncated,
    )
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/<projectId>/files/content")
@require_login
async def read_file(projectId: str) -> Response:  # noqa: N803  # matches the contract
    query = parse_query(ContentQuery, request.args)
    async with _maker()() as session:
        text, size, truncated = await service.read_file(
            session,
            _data_dir(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            query.area,
            query.path,
        )
    body = FileContent(
        area=query.area, path=query.path, size=size, content=text, truncated=truncated
    )
    return jsonify(body.model_dump(by_alias=True, mode="json"))
