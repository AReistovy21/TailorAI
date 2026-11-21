"""HTTP routes of the engine manager."""

from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import current_user, require_login
from app.core.jobs import service as jobs_service
from app.core.jobs.runner import JobHandler, JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import ApiModel, parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.lab.engines.manager import jobs, uploads
from app.lab.engines.manager.domain import InferenceConfig
from app.lab.engines.manager.errors import (
    EngineNotInCatalogError,
    EngineNotInstalledYetError,
)
from app.lab.engines.manager.manager import EngineManager
from app.lab.engines.manager.schemas import (
    CatalogEntryRead,
    CatalogList,
    EngineInstallCreate,
    EngineSessionRead,
    InstalledEngineRead,
    InstalledList,
    LocalEngineCreate,
    LocalEngineUpload,
    SessionCreate,
    SessionList,
)
from app.lab.engines.manager.wiring import LOCAL_DIR_NAME
from app.lab.generation.service import resolve_model
from app.lab.machines.target import resolve_machine_target

blueprint = Blueprint(
    "lab_engine_manager", __name__, url_prefix="/api/lab/engine-manager"
)


class InstalledQuery(ApiModel):
    model_format: str | None = None


def _manager() -> EngineManager:
    manager: EngineManager = current_app.extensions["lab_engine_manager"]
    return manager


def _json(body: ApiModel, status: int = 200) -> tuple[Response, int]:
    return jsonify(body.model_dump(by_alias=True, mode="json")), status


async def _submit(kind: str, handler: JobHandler) -> tuple[Response, int]:
    target = resolve_machine_target(None)
    async with get_core_session() as session:
        job, handler = await jobs_service.create_job(
            session,
            current_user().user_id,
            kind,
            target.id,
            {kind: handler},
            resolve_machine_target,
        )
    runner: JobRunner = current_app.extensions["jobs_runner"]
    runner.submit(handler, job.id, job.machine_id)
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    ), 202


@blueprint.get("/catalog")
@require_login
async def list_catalog() -> tuple[Response, int]:
    manager = _manager()
    installed = {e.id for e in manager.list_installed()}
    items = [
        CatalogEntryRead.from_domain(entry, installed=entry.id in installed)
        for entry in manager.catalog.values()
    ]
    return _json(CatalogList(items=items, total=len(items)))


@blueprint.post("/installs")
@require_login
async def install_engine() -> tuple[Response, int]:
    data = parse(EngineInstallCreate, request.get_json(silent=True), "body")
    manager = _manager()
    if data.engine_id not in manager.catalog:
        raise EngineNotInCatalogError()
    return await _submit(
        jobs.INSTALL_KIND, jobs.install_handler(manager, data.engine_id)
    )


@blueprint.post("/local")
@require_login
async def import_local_engine() -> tuple[Response, int]:
    data = parse(LocalEngineCreate, request.get_json(silent=True), "body")
    engine = _manager().import_local_engine(
        data.binary_path,
        data.name,
        data.supported_formats,
        data.preset_type,
        data.custom_args,
    )
    return _json(InstalledEngineRead.from_domain(engine), 201)


@blueprint.post("/local/upload")
@require_login
async def upload_local_engine() -> tuple[Response, int]:
    request.max_content_length = uploads.MAX_UPLOAD_BYTES
    form = request.form
    data = parse(
        LocalEngineUpload,
        {
            "name": form.get("name"),
            "supportedFormats": form.getlist("supportedFormats"),
            "presetType": form.get("presetType"),
            "executable": form.get("executable"),
            "customArgs": form.getlist("customArgs") or None,
        },
        "form",
    )
    data_dir: Path = current_app.extensions["lab_data_dir"]
    engine = uploads.upload_local_engine(
        _manager(),
        data_dir / LOCAL_DIR_NAME,
        data,
        request.files.getlist("files"),
    )
    return _json(InstalledEngineRead.from_domain(engine), 201)


@blueprint.get("/installed")
@require_login
async def list_installed() -> tuple[Response, int]:
    manager = _manager()
    wanted = parse_query(InstalledQuery, request.args).model_format
    engines = (
        manager.list_installed()
        if wanted is None
        else manager.list_compatible_engines(wanted)
    )
    items = [InstalledEngineRead.from_domain(e) for e in engines]
    return _json(InstalledList(items=items, total=len(items)))


def _no_folder(model_id: str) -> int | None:
    return None


@blueprint.post("/sessions")
@require_login
async def start_engine() -> tuple[Response, int]:
    data = parse(SessionCreate, request.get_json(silent=True), "body")
    manager = _manager()
    if all(e.id != data.engine_id for e in manager.list_installed()):
        raise EngineNotInstalledYetError()
    data_dir: Path = current_app.extensions["lab_data_dir"]
    # Sessions load single files only: a folder is never resolved here.
    model = resolve_model(data_dir / "models", data.model_file, None, _no_folder)
    config = InferenceConfig(
        model.ref, 0, gpu_layers=data.gpu_layers, context_size=data.context_size
    )
    return await _submit(
        jobs.START_KIND, jobs.start_handler(manager, data.engine_id, model.ref, config)
    )


@blueprint.get("/sessions")
@require_login
async def list_sessions() -> tuple[Response, int]:
    items = [EngineSessionRead.from_domain(s) for s in _manager().list_sessions()]
    return _json(SessionList(items=items, total=len(items)))


@blueprint.delete("/sessions/<sessionId>")
@require_login
async def stop_engine(sessionId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    _manager().stop_engine(parse_uuid(sessionId, "sessionId"))
    return "", 204
