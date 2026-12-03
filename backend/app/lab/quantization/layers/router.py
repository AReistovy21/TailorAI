"""HTTP routes of layer contribution analyses."""

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.jobs import service as jobs_service
from app.core.jobs.runner import JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.lab.machines.target import resolve_machine_target
from app.lab.quantization.layers import service
from app.lab.quantization.layers.schemas import LayerAnalysisCreate
from app.lab.quantization.layers.source import HiddenStateSource

blueprint = Blueprint("lab_layer_analyses", __name__, url_prefix="/api/lab")


def _lab_maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


@blueprint.post("/layer-analyses")
@require_login
async def start_layer_analysis() -> tuple[Response, int]:
    data = parse(LayerAnalysisCreate, request.get_json(silent=True), "body")
    maker = _lab_maker()
    owner_id = current_user().user_id
    data_dir = current_app.extensions["lab_data_dir"]
    source: HiddenStateSource = current_app.extensions["lab_layer_source"]

    async with maker() as lab_session:
        await service.check_analysis_request(
            lab_session, source, data_dir, owner_id, data
        )

    handler = service.layer_analysis_handler(maker, source, data_dir, owner_id, data)
    async with get_core_session() as core_session:
        job, handler = await jobs_service.create_job(
            core_session,
            owner_id,
            service.KIND,
            None,
            {service.KIND: handler},
            resolve_machine_target,
        )
    runner: JobRunner = current_app.extensions["jobs_runner"]
    runner.submit(handler, job.id, job.machine_id)
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    ), 202


@blueprint.get("/layer-analyses")
@require_login
async def list_layer_analyses() -> Response:
    query = parse_query(PageQuery, request.args)
    async with _lab_maker()() as session:
        body = await service.list_analyses(
            session, current_user().user_id, query.limit, query.offset
        )
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/layer-analyses/<analysisId>")
@require_login
async def get_layer_analysis(analysisId: str) -> Response:
    analysis_id = parse_uuid(analysisId, "analysisId")
    async with _lab_maker()() as session:
        body = await service.get_analysis(session, current_user().user_id, analysis_id)
    return jsonify(body.model_dump(by_alias=True, mode="json"))
