"""HTTP route of the fit estimate."""

from collections.abc import Mapping

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import current_user, require_login
from app.core.schemas import parse_query
from app.lab.catalog.errors import InvalidModelConfigError
from app.lab.fit import service
from app.lab.fit.estimate import FitOptions
from app.lab.fit.schemas import FitEstimateRead, FitQuery
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore
from app.lab.hf_connector.client import HubClient
from app.lab.hf_connector.service import InvalidConfigError
from app.lab.hf_connector.user_client import hub_client_for

blueprint = Blueprint("lab_fit", __name__, url_prefix="/api/lab/fit")


@blueprint.get("")
@require_login
async def get_fit() -> Response:
    query = parse_query(FitQuery, request.args)
    client: HubClient = await hub_client_for(current_user().user_id)
    probe: HardwareProbe = current_app.extensions["lab_hardware_probe"]
    store: ProfileStore = current_app.extensions["lab_profile_store"]
    table: Mapping[str, float] = current_app.extensions["lab_gpu_bandwidth"]
    options = FitOptions(context=query.context, kv_bits=query.kv_bits)
    try:
        result = service.estimate_for_model(
            client,
            probe,
            store,
            table,
            query.model_id,
            weight_file=query.weight_file,
            machine_id=query.machine_id,
            options=options,
        )
    except InvalidConfigError:
        raise InvalidModelConfigError() from None
    body = FitEstimateRead.from_domain(result, options)
    return jsonify(body.model_dump(by_alias=True))
