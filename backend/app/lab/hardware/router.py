"""HTTP route of the hardware inventory."""

from collections.abc import Mapping
from uuid import UUID

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import require_login
from app.core.schemas import ApiModel, parse_query
from app.lab.hardware import service
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.schemas import HardwareRead
from app.lab.hardware.store import ProfileStore
from app.lab.machines.target import resolve_machine_target

blueprint = Blueprint("lab_hardware", __name__, url_prefix="/api/lab")


class HardwareQuery(ApiModel):
    machine_id: UUID | None = None


@blueprint.get("/hardware")
@require_login
async def get_hardware() -> Response:
    resolve_machine_target(parse_query(HardwareQuery, request.args).machine_id)
    probe: HardwareProbe = current_app.extensions["lab_hardware_probe"]
    store: ProfileStore = current_app.extensions["lab_profile_store"]
    table: Mapping[str, float] = current_app.extensions["lab_gpu_bandwidth"]
    hardware = service.get_hardware(probe, store, table)
    return jsonify(HardwareRead.from_domain(hardware).model_dump(by_alias=True))
