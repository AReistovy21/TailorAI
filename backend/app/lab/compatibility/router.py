"""HTTP route of the compatibility check."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import require_login
from app.core.schemas import parse_query
from app.lab.compatibility.schemas import CompatibilityQuery, CompatibilityRead
from app.lab.compatibility.service import check_file
from app.lab.engines.registry import EngineRegistry
from app.lab.machines.target import resolve_machine_target

blueprint = Blueprint("lab_compatibility", __name__, url_prefix="/api/lab")


@blueprint.get("/compatibility")
@require_login
async def get_compatibility() -> Response:
    query = parse_query(CompatibilityQuery, request.args)
    resolve_machine_target(query.machine_id)
    registry: EngineRegistry = current_app.extensions["lab_engines"]
    gpu_arch = None
    if query.gpu_arch:
        major, minor = query.gpu_arch.split(".")
        gpu_arch = (int(major), int(minor))
    weight_format, verdict = check_file(
        registry, query.engine, query.weight_file, gpu_arch
    )
    body = CompatibilityRead(
        enabled=verdict.enabled,
        blocked_reason=verdict.blocked_reason,
        weight_format=weight_format,
    )
    return jsonify(body.model_dump(by_alias=True, mode="json"))
