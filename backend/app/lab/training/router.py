"""HTTP routes of training: gate (P6.1), datasets (P6.2), and runs (P6.3)."""

from collections.abc import Mapping
from uuid import UUID

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import (
    NotFoundError,
    RequestValidationError,
    ServiceUnavailableError,
)
from app.core.jobs.runner import JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import PageQuery, parse, parse_query
from app.db.core import get_core_session
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore
from app.lab.training import datasets, gate, runs
from app.lab.training.colab import colab_deps
from app.lab.training.schemas import DatasetForm, TrainingCreate, TrainingGateQuery
from app.lab.training.trainer import Trainer

blueprint = Blueprint("lab_training", __name__, url_prefix="/api/lab")


def _lab_maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


@blueprint.get("/training/gate")
@require_login
async def get_training_gate() -> Response:
    query = parse_query(TrainingGateQuery, request.args)
    try:
        machine_id = UUID(query.machine_id) if query.machine_id else None
    except ValueError:
        raise NotFoundError("machine_not_found", "Machine not found.") from None
    probe: HardwareProbe = current_app.extensions["lab_hardware_probe"]
    store: ProfileStore = current_app.extensions["lab_profile_store"]
    table: Mapping[str, float] = current_app.extensions["lab_gpu_bandwidth"]
    body = gate.training_gate(probe, store, table, query.method, machine_id)
    return jsonify(body.model_dump(by_alias=True))


@blueprint.post("/training-datasets")
@require_login
async def import_training_dataset() -> tuple[Response, int]:
    form = parse(DatasetForm, request.form.to_dict(), "body")
    upload = request.files.get("file")
    if upload is None:
        raise RequestValidationError(
            [{"loc": ["body", "file"], "msg": "Field required"}]
        )
    async with _lab_maker()() as session:
        body = await datasets.import_dataset(
            session,
            current_app.extensions["lab_data_dir"],
            current_user().user_id,
            upload.stream,
            upload.filename,
            form.name,
        )
    return jsonify(body.model_dump(by_alias=True, mode="json")), 201


@blueprint.get("/training-datasets")
@require_login
async def list_training_datasets() -> Response:
    query = parse_query(PageQuery, request.args)
    async with _lab_maker()() as session:
        body = await datasets.list_datasets(
            session, current_user().user_id, query.limit, query.offset
        )
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.post("/training-runs")
@require_login
async def start_training_run() -> tuple[Response, int]:
    data = parse(TrainingCreate, request.get_json(silent=True), "body")
    maker = _lab_maker()
    runner: JobRunner = current_app.extensions["jobs_runner"]
    trainer: Trainer = current_app.extensions["lab_trainer"]
    probe: HardwareProbe = current_app.extensions["lab_hardware_probe"]
    store: ProfileStore = current_app.extensions["lab_profile_store"]
    table: Mapping[str, float] = current_app.extensions["lab_gpu_bandwidth"]
    owner_id = current_user().user_id
    async with get_core_session() as core_session:
        job = await runs.start_training(
            core_session,
            maker,
            runner,
            trainer,
            probe,
            store,
            table,
            current_app.extensions["lab_data_dir"],
            owner_id,
            data,
            colab=colab_deps(current_app.extensions, owner_id),
        )
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    ), 202


@blueprint.get("/training-runs")
@require_login
async def list_training_runs() -> Response:
    query = parse_query(PageQuery, request.args)
    runner: JobRunner = current_app.extensions["jobs_runner"]
    async with _lab_maker()() as session, get_core_session() as core_session:
        body = await runs.list_runs(
            session,
            core_session,
            runner,
            current_user().user_id,
            query.limit,
            query.offset,
        )
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/training-runs/<runId>")
@require_login
async def get_training_run(runId: str) -> Response:  # noqa: N803  # matches contract
    try:
        run_id = UUID(runId)
    except ValueError:
        raise NotFoundError(
            "training_run_not_found", "Training run not found."
        ) from None
    runner: JobRunner = current_app.extensions["jobs_runner"]
    async with _lab_maker()() as session, get_core_session() as core_session:
        body = await runs.get_run(
            session, core_session, runner, current_user().user_id, run_id
        )
    return jsonify(body.model_dump(by_alias=True, mode="json"))
