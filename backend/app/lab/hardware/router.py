"""HTTP route of the hardware inventory."""

from collections.abc import Mapping

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.errors import NotAuthenticatedError
from app.core.sessions import SessionStore
from app.fit.auth.csrf import FIT_SESSION_COOKIE, load_fit_session
from app.lab.hardware import service
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore

blueprint = Blueprint("lab_hardware", __name__, url_prefix="/api/lab")


@blueprint.get("/hardware")
async def get_hardware() -> Response:
    sessions: SessionStore = current_app.extensions["suite_session_store"]
    if load_fit_session(sessions, request.cookies.get(FIT_SESSION_COOKIE)) is None:
        raise NotAuthenticatedError("not_authenticated", "Sign in first")
    probe: HardwareProbe = current_app.extensions["lab_hardware_probe"]
    store: ProfileStore = current_app.extensions["lab_profile_store"]
    table: Mapping[str, float] = current_app.extensions["lab_gpu_bandwidth"]
    return jsonify(service.get_hardware(probe, store, table).model_dump(by_alias=True))
