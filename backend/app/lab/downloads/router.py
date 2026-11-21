"""HTTP routes of model downloads."""

from pathlib import Path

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
from app.lab.hf_connector.client import HubClient, HubFileSource
from app.lab.machines.target import resolve_machine_target

blueprint = Blueprint("lab_downloads", __name__, url_prefix="/api/lab/models/downloads")


@blueprint.post("")
@require_login
async def start_download() -> tuple[Response, int]:
    data = parse(ModelDownloadCreate, request.get_json(silent=True), "body")
    owner_id = current_user().user_id
    target = resolve_machine_target(data.machine_id)
    data_dir: Path = current_app.extensions["lab_data_dir"]
    hub: HubClient = current_app.extensions["lab_hub_client"]
    plan = service.plan_download(
        hub, data_dir / "models", data.model_id, data.file_name
    )
    active: service.ActiveDownloads = current_app.extensions["lab_active_downloads"]
    key = (owner_id, plan.model_id, plan.file_name)
    if not active.claim(key):
        raise DownloadAlreadyRunningError()
    store = DownloadStore(data_dir)
    source: HubFileSource = current_app.extensions["lab_hub_client"]
    handler = service.make_handler(plan, source, store, owner_id)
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
        store.write(service.start_record(job.id, owner_id, plan))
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


@blueprint.get("")
@require_login
async def list_downloads() -> Response:
    query = parse_query(PageQuery, request.args)
    async with get_core_session() as session:
        jobs, total = await jobs_service.list_jobs(
            session,
            current_user().user_id,
            service.KIND,
            JobStatus.SUCCEEDED,
            query.limit,
            query.offset,
        )
    store = DownloadStore(current_app.extensions["lab_data_dir"])
    items = []
    for job in jobs:
        record = store.read(job.id)
        if record is not None:
            items.append(
                ModelDownloadRead(
                    id=job.id,
                    model_id=record.model_id,
                    file_name=record.file_name,
                    size_bytes=record.size_bytes,
                    sha256=record.sha256,
                    status="succeeded",
                )
            )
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
            "sizeBytes": record.size_bytes,
            "sha256": record.sha256 if done else None,
            "status": job.status,
        }
    )
    return jsonify(body.model_dump(by_alias=True, mode="json"))
