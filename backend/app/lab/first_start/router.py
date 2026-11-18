"""HTTP route of the first-start filter."""

from collections.abc import Mapping

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import require_login
from app.core.schemas import parse_query
from app.lab.first_start import service
from app.lab.first_start.schemas import FirstStartList, FirstStartQuery
from app.lab.fit.estimate import FitOptions
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore

blueprint = Blueprint("lab_first_start", __name__, url_prefix="/api/lab/first-start")


@blueprint.get("/models")
@require_login
async def list_models() -> Response:
    query = parse_query(FirstStartQuery, request.args)
    client: service.HubSearchAndInfo = current_app.extensions["lab_hub_client"]
    probe: HardwareProbe = current_app.extensions["lab_hardware_probe"]
    store: ProfileStore = current_app.extensions["lab_profile_store"]
    table: Mapping[str, float] = current_app.extensions["lab_gpu_bandwidth"]
    options = FitOptions(context=query.context, kv_bits=query.kv_bits)
    page = service.list_runnable(
        client,
        probe,
        store,
        table,
        query.family,
        machine_id=query.machine_id,
        options=options,
        limit=query.limit,
        offset=query.offset,
    )
    return jsonify(FirstStartList.from_domain(page, options).model_dump(by_alias=True))
