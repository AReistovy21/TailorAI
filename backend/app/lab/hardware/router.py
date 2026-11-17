"""HTTP route of the hardware inventory."""

from collections.abc import Mapping

from flask import Blueprint, Response, current_app, jsonify

from app.fit.auth.guard import require_fit_login
from app.lab.hardware import service
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.schemas import HardwareRead
from app.lab.hardware.store import ProfileStore

blueprint = Blueprint("lab_hardware", __name__, url_prefix="/api/lab")


@blueprint.get("/hardware")
@require_fit_login
async def get_hardware() -> Response:
    probe: HardwareProbe = current_app.extensions["lab_hardware_probe"]
    store: ProfileStore = current_app.extensions["lab_profile_store"]
    table: Mapping[str, float] = current_app.extensions["lab_gpu_bandwidth"]
    hardware = service.get_hardware(probe, store, table)
    return jsonify(HardwareRead.from_domain(hardware).model_dump(by_alias=True))
