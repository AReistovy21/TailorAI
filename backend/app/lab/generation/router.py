"""HTTP route that starts a generation job."""

from pathlib import Path

from flask import Blueprint, Response, current_app, request

from app.core.auth.guard import current_user, require_login
from app.core.jobs import service as jobs_service
from app.core.jobs.runner import JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import parse
from app.db.core import get_core_session
from app.lab.downloads import service as downloads
from app.lab.downloads.store import DownloadStore
from app.lab.engines.contract import GenerationRequest
from app.lab.engines.registry import EngineRegistry
from app.lab.generation import service
from app.lab.generation.constraints import Constraint, Grammar, JsonSchema
from app.lab.generation.schemas import GenerationCreate
from app.lab.machines.target import resolve_machine_target

blueprint = Blueprint("lab_generation", __name__, url_prefix="/api/lab")


@blueprint.post("/generate")
@require_login
async def start_generation() -> tuple[Response, int]:
    data = parse(GenerationCreate, request.get_json(silent=True), "body")
    owner_id = current_user().user_id
    target = resolve_machine_target(data.machine_id)
    registry: EngineRegistry = current_app.extensions["lab_engines"]
    spec = service.require_engine(registry, data.engine)
    service.check_model_kind(spec, data.model_file, data.model_name)
    data_dir: Path = current_app.extensions["lab_data_dir"]
    store = DownloadStore(data_dir)
    model = service.resolve_model(
        data_dir / "models",
        data.model_file,
        data.model_name,
        lambda model_id: downloads.finished_folder_size(store, owner_id, model_id),
    )
    generation = GenerationRequest(
        prompt=data.prompt,
        max_tokens=data.max_tokens,
        chat=data.prompt_format == "chat",
    )
    constraint: Constraint | None = None
    if data.grammar is not None:
        constraint = Grammar(data.grammar)
    elif data.json_schema is not None:
        constraint = JsonSchema(data.json_schema)
    if constraint is not None:
        generation = service.constrain(spec, generation, constraint)
    handler = service.make_handler(
        registry,
        data.engine,
        data.context,
        generation,
        model,
        current_app.extensions["lab_hardware_probe"],
        current_app.extensions["lab_profile_store"],
    )
    runner: JobRunner = current_app.extensions["jobs_runner"]
    with service.LIVE_JOBS_LOCK:
        async with get_core_session() as session:
            await service.require_no_live_generation(session, runner, owner_id)
            job, handler = await jobs_service.create_job(
                session,
                owner_id,
                service.KIND,
                target.id,
                {service.KIND: handler},
                resolve_machine_target,
            )
        runner.submit(handler, job.id, job.machine_id)
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    ), 202
