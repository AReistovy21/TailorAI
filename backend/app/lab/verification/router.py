"""HTTP routes that start a verification or a verified generation job."""

from pathlib import Path

from flask import Blueprint, Response, current_app, request

from app.core.auth.guard import current_user, require_login
from app.core.jobs import service as jobs_service
from app.core.jobs.models import Job
from app.core.jobs.runner import JobHandler, JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import parse
from app.db.core import get_core_session
from app.lab.downloads import service as downloads
from app.lab.downloads.store import DownloadStore
from app.lab.engines.contract import GenerationRequest
from app.lab.engines.registry import EngineRegistry
from app.lab.generation import service as generation
from app.lab.generation.constraints import Constraint, Grammar, JsonSchema
from app.lab.machines.target import resolve_machine_target
from app.lab.sandbox.service import ContainerSandbox
from app.lab.verification import service
from app.lab.verification.schemas import VerificationCreate, VerifiedGenerationCreate

blueprint = Blueprint("lab_verification", __name__, url_prefix="/api/lab")


@blueprint.post("/verifications")
@require_login
async def start_verification() -> tuple[Response, int]:
    data = parse(VerificationCreate, request.get_json(silent=True), "body")
    owner_id = current_user().user_id
    target = resolve_machine_target(data.machine_id)
    service.require_gates_supported(data.language, data.gates)
    sandbox: ContainerSandbox = current_app.extensions["lab_sandbox"]
    service.require_sandbox(sandbox, data.gates)
    check = service.make_check(
        sandbox,
        current_app.extensions["lab_data_dir"],
        data.language,
        data.gates,
        data.timeout_seconds,
    )
    handler = service.make_verification_handler(check, data.code)
    runner: JobRunner = current_app.extensions["jobs_runner"]
    async with get_core_session() as session:
        await service.require_free_verification_slot(session, runner, owner_id)
        job, handler = await jobs_service.create_job(
            session,
            owner_id,
            service.KIND_VERIFICATION,
            target.id,
            {service.KIND_VERIFICATION: handler},
            resolve_machine_target,
        )
    return _queued(job, handler)


@blueprint.post("/verified-generations")
@require_login
async def start_verified_generation() -> tuple[Response, int]:
    data = parse(VerifiedGenerationCreate, request.get_json(silent=True), "body")
    owner_id = current_user().user_id
    target = resolve_machine_target(data.machine_id)
    service.require_gates_supported(data.language, data.gates)
    registry: EngineRegistry = current_app.extensions["lab_engines"]
    spec = generation.require_engine(registry, data.engine)
    generation.check_model_kind(spec, data.model_file, data.model_name)
    data_dir: Path = current_app.extensions["lab_data_dir"]
    store = DownloadStore(data_dir)
    model = generation.resolve_model(
        data_dir / "models",
        data.model_file,
        data.model_name,
        lambda model_id: downloads.finished_folder_size(store, owner_id, model_id),
    )
    generation_request = GenerationRequest(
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
        generation_request = generation.constrain(spec, generation_request, constraint)
    sandbox: ContainerSandbox = current_app.extensions["lab_sandbox"]
    service.require_sandbox(sandbox, data.gates)
    check = service.make_check(
        sandbox, data_dir, data.language, data.gates, data.timeout_seconds
    )
    handler = service.make_verified_generation_handler(
        registry,
        data.engine,
        data.context,
        model,
        generation_request,
        check,
        data.max_attempts,
        data.temperature_start,
        data.temperature_step,
    )
    runner: JobRunner = current_app.extensions["jobs_runner"]
    async with get_core_session() as session:
        await generation.require_no_live_generation(session, runner, owner_id)
        job, handler = await jobs_service.create_job(
            session,
            owner_id,
            service.KIND_VERIFIED_GENERATION,
            target.id,
            {service.KIND_VERIFIED_GENERATION: handler},
            resolve_machine_target,
        )
    return _queued(job, handler)


def _queued(job: Job, handler: JobHandler) -> tuple[Response, int]:
    runner: JobRunner = current_app.extensions["jobs_runner"]
    runner.submit(handler, job.id, job.machine_id)
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    ), 202
