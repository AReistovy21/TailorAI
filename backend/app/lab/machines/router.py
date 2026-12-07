"""HTTP routes of machines (`contracts/P11.1.openapi.json`)."""

from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.jobs import remote as remote_jobs
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore
from app.lab.machines import service, targets
from app.lab.machines.models import RemoteMachine
from app.lab.machines.schemas import (
    MachineCreate,
    MachineList,
    MachineRead,
    MachineWithToken,
    RemoteJobCreate,
    RemoteJobStarted,
    TargetList,
    TargetRead,
    TargetsQuery,
    downloads_page,
)

blueprint = Blueprint("lab_machines", __name__, url_prefix="/api/lab")


def _maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


def _dump(body: MachineRead | MachineWithToken) -> Response:
    return jsonify(body.model_dump(by_alias=True, mode="json"))


def _with_token(machine: RemoteMachine, token: str) -> MachineWithToken:
    return MachineWithToken(machine=MachineRead.from_remote(machine), token=token)


@blueprint.get("/machines")
@require_login
async def list_machines() -> Response:
    probe: HardwareProbe = current_app.extensions["lab_hardware_probe"]
    store: ProfileStore = current_app.extensions["lab_profile_store"]
    table: Mapping[str, float] = current_app.extensions["lab_gpu_bandwidth"]
    maker = current_app.extensions.get("lab_sessionmaker")  # optional database
    owner_id = current_user().user_id
    remote: list[RemoteMachine] = []
    busy: set[UUID] = set()
    if maker is not None:
        async with maker() as session:
            remote = await service.list_for_owner(session, owner_id)
    if remote:  # running jobs live in the Core database
        async with current_app.extensions["core_sessionmaker"]() as core:
            await remote_jobs.reap_remote(core, datetime.now(UTC))
            busy = await remote_jobs.running_machine_ids(core, owner_id)
    items = [
        MachineRead.from_domain(m) for m in service.list_machines(probe, store, table)
    ]
    items += [MachineRead.from_remote(m, m.id in busy) for m in remote]
    body = MachineList(items=items, total=len(items))
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/machines/targets")
@require_login
async def list_targets() -> Response:
    query = parse_query(TargetsQuery, request.args)
    async with current_app.extensions["core_sessionmaker"]() as core:
        found = await targets.list_targets(
            current_app.extensions.get("lab_sessionmaker"),
            core,
            current_app.extensions["hf_token_cipher"],
            current_user().user_id,
            query.job_type,
        )
    items = [TargetRead.model_validate(t) for t in found]
    body = TargetList(items=items, total=len(items))
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.post("/machines")
@require_login
async def create_machine() -> tuple[Response, int]:
    data = parse(MachineCreate, request.get_json(silent=True), "body")
    async with _maker()() as session:
        machine, token = await service.create(
            session, current_user().user_id, data.name
        )
        return _dump(_with_token(machine, token)), 201


@blueprint.patch("/machines/<machineId>")
@require_login
async def rename_machine(machineId: str) -> Response:  # noqa: N803  # matches the contract
    data = parse(MachineCreate, request.get_json(silent=True), "body")
    async with _maker()() as session:
        machine = await service.rename(
            session,
            current_user().user_id,
            parse_uuid(machineId, "machineId"),
            data.name,
        )
        return _dump(MachineRead.from_remote(machine))


@blueprint.delete("/machines/<machineId>")
@require_login
async def remove_machine(machineId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    async with _maker()() as session:
        await service.remove(
            session, current_user().user_id, parse_uuid(machineId, "machineId")
        )
    return "", 204


@blueprint.post("/machines/<machineId>/token")
@require_login
async def rotate_machine_token(machineId: str) -> Response:  # noqa: N803  # matches the contract
    async with _maker()() as session:
        machine, token = await service.rotate_token(
            session, current_user().user_id, parse_uuid(machineId, "machineId")
        )
        return _dump(_with_token(machine, token))


@blueprint.post("/machines/<machineId>/jobs")
@require_login
async def start_remote_job(machineId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    machine_id = parse_uuid(machineId, "machineId")
    data = parse(RemoteJobCreate, request.get_json(silent=True), "body")
    async with (
        _maker()() as lab,
        current_app.extensions["core_sessionmaker"]() as core,
    ):
        job_id = await service.start_remote_job(
            lab, core, current_user().user_id, machine_id, data.kind, data.params
        )
    body = RemoteJobStarted(job_id=job_id)
    return jsonify(body.model_dump(by_alias=True, mode="json")), 201


@blueprint.get("/machines/<machineId>/downloads")
@require_login
async def list_remote_downloads(machineId: str) -> Response:  # noqa: N803  # matches the contract
    machine_id = parse_uuid(machineId, "machineId")
    query = parse_query(PageQuery, request.args)
    async with _maker()() as session:
        rows, total = await service.list_downloads(
            session, current_user().user_id, machine_id, query.limit, query.offset
        )
        body = downloads_page(rows, total)
    return jsonify(body.model_dump(by_alias=True, mode="json"))
