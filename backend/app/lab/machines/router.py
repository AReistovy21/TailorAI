"""HTTP route of the machines list."""

from collections.abc import Mapping

from flask import Blueprint, Response, current_app, jsonify

from app.core.auth.guard import require_login
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore
from app.lab.machines import service
from app.lab.machines.schemas import MachineList, MachineRead

blueprint = Blueprint("lab_machines", __name__, url_prefix="/api/lab")


@blueprint.get("/machines")
@require_login
async def list_machines() -> Response:
    probe: HardwareProbe = current_app.extensions["lab_hardware_probe"]
    store: ProfileStore = current_app.extensions["lab_profile_store"]
    table: Mapping[str, float] = current_app.extensions["lab_gpu_bandwidth"]
    items = [
        MachineRead.from_domain(m) for m in service.list_machines(probe, store, table)
    ]
    body = MachineList(items=items, total=len(items))
    return jsonify(body.model_dump(by_alias=True, mode="json"))
