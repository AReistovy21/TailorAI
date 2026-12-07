"""HTTP routes of model downloads."""

from pathlib import Path
from uuid import UUID

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import current_user, require_login
from app.core.jobs import service as jobs_service
from app.core.jobs.models import JobStatus
from app.core.jobs.runner import JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.lab.downloads import service
from app.lab.downloads.errors import DownloadAlreadyRunningError, DownloadNotFoundError
from app.lab.downloads.schemas import (
    ModelDownloadCreate,
    ModelDownloadList,
    ModelDownloadRead,
)
from app.lab.downloads.store import DownloadStore
from app.lab.hf_connector.user_client import hub_client_for
from app.lab.machines import service as machines
from app.lab.machines.target import resolve_machine_target

blueprint = Blueprint("lab_downloads", __name__, url_prefix="/api/lab/models/downloads")


@blueprint.post("")
@require_login
async def start_download() -> tuple[Response, int]:
    data = parse(ModelDownloadCreate, request.get_json(silent=True), "body")
    owner_id = current_user().user_id
    lab = current_app.extensions.get("lab_sessionmaker")
    target = await machines.resolve_job_target(
        lab, owner_id, data.machine_id, "download"
    )
    if not target.is_local:
        return await _start_remote(data, owner_id, target.id), 202
    data_dir: Path = current_app.extensions["lab_data_dir"]
    store = DownloadStore(data_dir)
    client = await hub_client_for(owner_id)
    prepared = service.prepare_download(
        client,
        client,
        store,
        data_dir / "models",
        owner_id,
        data.model_id,
        data.file_name,
    )
    active: service.ActiveDownloads = current_app.extensions["lab_active_downloads"]
    key, handler = prepared.key, prepared.handler
    if not active.claim(key):
        raise DownloadAlreadyRunningError()
    try:
        async with get_core_session() as session:
            job, handler = await jobs_service.create_job(
                session,
                owner_id,
                service.KIND,
                target.id,
                {service.KIND: handler},
                resolve_machine_target,
            )
        store.write(prepared.start_record(job.id))
        runner: JobRunner = current_app.extensions["jobs_runner"]
        runner.submit(handler, job.id, job.machine_id)
        active.attach(key, job.id)
    except BaseException:
        active.release(key)
        raise
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    ), 202


async def _start_remote(
    data: ModelDownloadCreate, owner_id: UUID, machine_id: UUID
) -> Response:
    """Queue the download on the caller's agent; the local records stay untouched."""
    params: dict[str, object] = {
        "repoId": data.model_id,
        "revision": "main",
        "filename": data.file_name,
        "targetDirName": data.model_id.replace("/", "--"),
    }
    async with (
        current_app.extensions["lab_sessionmaker"]() as lab,
        get_core_session() as core,
    ):
        job_id = await machines.start_remote_job(
            lab, core, owner_id, machine_id, "model_download", params
        )
        job = await jobs_service.get_job(core, owner_id, job_id)
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    )


@blueprint.get("")
@require_login
async def list_downloads() -> Response:
    query = parse_query(PageQuery, request.args)
    store = DownloadStore(current_app.extensions["lab_data_dir"])
    async with get_core_session() as session:
        page, total = await service.list_finished(
            session, store, current_user().user_id, query.limit, query.offset
        )
    items = [
        ModelDownloadRead(
            id=job_id,
            model_id=record.model_id,
            file_name=record.file_name,
            kind=record.kind,
            size_bytes=record.size_bytes,
            sha256=record.sha256,
            status="succeeded",
        )
        for job_id, record in page
    ]
    body = ModelDownloadList(items=items, total=total)
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/<downloadId>")
@require_login
async def get_download(downloadId: str) -> Response:  # noqa: N803  # matches the contract
    job_id = parse_uuid(downloadId, "downloadId")
    async with get_core_session() as session:
        job = await jobs_service.get_job(session, current_user().user_id, job_id)
    if job is None or job.kind != service.KIND:
        raise DownloadNotFoundError()
    store = DownloadStore(current_app.extensions["lab_data_dir"])
    record = store.read(job.id)
    if record is None:
        raise DownloadNotFoundError()
    done = job.status == JobStatus.SUCCEEDED
    body = ModelDownloadRead.model_validate(
        {
            "id": job.id,
            "modelId": record.model_id,
            "fileName": record.file_name,
            "kind": record.kind,
            "sizeBytes": record.size_bytes,
            "sha256": record.sha256 if done else None,
            "status": job.status,
        }
    )
    return jsonify(body.model_dump(by_alias=True, mode="json"))
