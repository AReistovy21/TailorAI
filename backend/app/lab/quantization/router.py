"""HTTP routes of quantizations."""

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError, UnprocessableError
from app.core.jobs import service as jobs_service
from app.core.jobs.runner import JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import PageQuery, parse, parse_query
from app.db.core import get_core_session
from app.lab.compatibility.rule import check_compatibility
from app.lab.engines.registry import EngineRegistry
from app.lab.machines import service as machines
from app.lab.machines.target import resolve_machine_target
from app.lab.quantization import history
from app.lab.quantization.datasets import resolve_dataset_file
from app.lab.quantization.registry import PluginRegistry
from app.lab.quantization.schemas import (
    OptionsQuery,
    QuantizationCreate,
    QuantizationOption,
    QuantizationOptionList,
)
from app.lab.quantization.wiring import (
    KIND,
    engine_capabilities,
    parse_gpu_arch,
    quantization_handler,
    resolve_source,
)
from app.lab.recipes.schema import Recipe
from app.lab.recipes.validity import Goal, check_recipe, plugin_gpu_reason

blueprint = Blueprint("lab_quantization", __name__, url_prefix="/api/lab")


def _lab_maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


@blueprint.get("/quantizations/options")
@require_login
async def list_options() -> Response:
    query = parse_query(OptionsQuery, request.args)
    resolve_machine_target(query.machine_id)
    engines: EngineRegistry = current_app.extensions["lab_engines"]
    plugins: PluginRegistry = current_app.extensions["lab_quantizers"]
    caps = engine_capabilities(engines, query.engine)
    gpu_arch = parse_gpu_arch(query.gpu_arch)
    items = []
    for meta in plugins.metadata():
        for format_ in sorted(meta.formats):
            verdict = check_compatibility(caps, format_, gpu_arch)
            gpu_reason = plugin_gpu_reason(meta, gpu_arch)
            items.append(
                QuantizationOption(
                    method=meta.method,
                    label=meta.label,
                    output=meta.output,
                    format=format_,
                    enabled=verdict.enabled and gpu_reason is None,
                    blocked_reason=verdict.blocked_reason or gpu_reason,
                    calibration=meta.calibration,
                    typical_seconds=meta.typical_seconds,
                )
            )
    body = QuantizationOptionList(items=items)
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/quantizations")
@require_login
async def list_history() -> Response:
    query = parse_query(PageQuery, request.args)
    body = await history.list_runs(
        _lab_maker(),
        get_core_session,
        current_user().user_id,
        query.limit,
        query.offset,
    )
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.post("/quantizations")
@require_login
async def start_quantization() -> tuple[Response, int]:
    data = parse(QuantizationCreate, request.get_json(silent=True), "body")
    maker = _lab_maker()
    owner_id = current_user().user_id
    target = await machines.resolve_job_target(
        maker, owner_id, data.machine_id, "quantization"
    )
    if not target.is_local:  # the Colab runner lands in its own PR
        raise UnprocessableError(
            "job_type_not_supported_on_machine",
            "Quantization cannot run on this machine yet.",
        )
    plugins: PluginRegistry = current_app.extensions["lab_quantizers"]
    recipe = Recipe(
        source_model=data.source_model,
        method=data.method,
        format=data.format,
        calibration_dataset=data.calibration_dataset,
        tensor_overrides=data.tensor_overrides or {},
    )
    plugin = plugins.for_recipe(recipe)
    data_dir = current_app.extensions["lab_data_dir"]
    resolve_source(data_dir, recipe.source_model)
    if recipe.calibration_dataset is not None:
        resolve_dataset_file(data_dir, recipe.calibration_dataset)
    caps = engine_capabilities(current_app.extensions["lab_engines"], data.engine)
    validity = check_recipe(
        recipe,
        caps,
        plugin.metadata,
        parse_gpu_arch(data.gpu_arch),
        plugin.estimate(recipe),
        Goal(),
    )
    if not validity.valid:
        raise UnprocessableError("recipe_invalid", " ".join(validity.reasons))
    handler = quantization_handler(maker, plugins, data_dir, owner_id, recipe)
    async with get_core_session() as session:
        job, handler = await jobs_service.create_job(
            session, owner_id, KIND, target.id, {KIND: handler}, resolve_machine_target
        )
    try:
        async with maker() as lab_session:
            await history.record_run(
                lab_session, owner_id, job.id, recipe, data.engine, job.machine_id
            )
    except Exception:
        async with get_core_session() as session:
            await jobs_service.cancel_job(session, owner_id, job.id)
        raise
    runner: JobRunner = current_app.extensions["jobs_runner"]
    runner.submit(handler, job.id, job.machine_id)
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    ), 202
