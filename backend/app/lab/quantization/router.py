"""HTTP routes of quantizations."""

from uuid import UUID

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError, UnprocessableError
from app.core.jobs import service as jobs_service
from app.core.jobs.runner import JobHandler, JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import PageQuery, parse, parse_query
from app.db.core import get_core_session
from app.lab.compatibility.rule import check_compatibility
from app.lab.engines.registry import EngineRegistry
from app.lab.machines import service as machines
from app.lab.machines.colab.oauth import service as oauth_service
from app.lab.machines.colab.oauth.token_provider import ColabTokenProvider
from app.lab.machines.target import (
    COLAB_MACHINE_ID,
    LOCAL_MACHINE_ID,
    MachineTarget,
    resolve_machine_target,
)
from app.lab.quantization import history
from app.lab.quantization.colab import (
    build_colab_api,
    colab_options,
    colab_quantization_handler,
    colab_spec,
)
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
    if query.machine_id == COLAB_MACHINE_ID:  # Colab brings its own llama.cpp
        body = QuantizationOptionList(items=colab_options())
        return jsonify(body.model_dump(by_alias=True, mode="json"))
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


async def _colab_connected(owner_id: UUID) -> bool:
    cipher = current_app.extensions["hf_token_cipher"]
    async with get_core_session() as session:
        return await oauth_service.is_colab_connected(session, cipher, owner_id)


async def _start_colab(
    data: QuantizationCreate,
    maker: async_sessionmaker[AsyncSession],
    owner_id: UUID,
    machine_id: UUID,
) -> tuple[Response, int]:
    """Quantize a public Hugging Face model on the caller's Google Colab."""
    recipe = Recipe(
        source_model=data.source_model,
        method=data.method,
        format=data.format,
        calibration_dataset=data.calibration_dataset,
        tensor_overrides=data.tensor_overrides or {},
    )
    spec = colab_spec(recipe, data.accelerator)
    config, oauth_client = (
        current_app.extensions.get("colab_oauth_config"),
        current_app.extensions.get("colab_oauth_client"),
    )
    if config is None or oauth_client is None:
        raise ServiceUnavailableError(
            "colab_oauth_not_configured",
            "Google Colab OAuth is not configured on this server.",
        )
    provider = ColabTokenProvider(
        user_id=owner_id,
        sessions=current_app.extensions["core_sessionmaker"],
        cipher=current_app.extensions["hf_token_cipher"],
        oauth_client=oauth_client,
    )
    factory = current_app.extensions.get("colab_api_factory") or build_colab_api
    handler = colab_quantization_handler(
        maker,
        factory(provider),
        current_app.extensions["lab_data_dir"],
        owner_id,
        recipe,
        spec,
    )
    return await _submit(handler, owner_id, machine_id, recipe, data.engine, maker)


@blueprint.post("/quantizations")
@require_login
async def start_quantization() -> tuple[Response, int]:
    data = parse(QuantizationCreate, request.get_json(silent=True), "body")
    maker = _lab_maker()
    owner_id = current_user().user_id
    target = await machines.resolve_job_target(
        maker,
        owner_id,
        data.machine_id,
        "quantization",
        lambda: _colab_connected(owner_id),
    )
    if target.kind == "colab":
        return await _start_colab(data, maker, owner_id, target.id)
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
    return await _submit(handler, owner_id, target.id, recipe, data.engine, maker)


async def _submit(
    handler: JobHandler,
    owner_id: UUID,
    machine_id: UUID,
    recipe: Recipe,
    engine: str,
    maker: async_sessionmaker[AsyncSession],
) -> tuple[Response, int]:
    async with get_core_session() as session:
        job, handler = await jobs_service.create_job(
            session, owner_id, KIND, machine_id, {KIND: handler}, _job_machine
        )
    try:
        async with maker() as lab_session:
            await history.record_run(
                lab_session, owner_id, job.id, recipe, engine, job.machine_id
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


def _job_machine(machine_id: UUID | None) -> MachineTarget:
    """The target was already resolved: a stored job just keeps its id."""
    assert machine_id is not None
    return MachineTarget(id=machine_id, is_local=machine_id == LOCAL_MACHINE_ID)
