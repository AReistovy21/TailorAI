"""HTTP route of the engine list."""

from uuid import UUID

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import require_login
from app.core.schemas import ApiModel, parse_query
from app.lab.engines.registry import EngineRegistry
from app.lab.engines.schemas import EngineList, EngineRead
from app.lab.machines.target import resolve_machine_target

blueprint = Blueprint("lab_engines", __name__, url_prefix="/api/lab")


class EnginesQuery(ApiModel):
    machine_id: UUID | None = None


@blueprint.get("/engines")
@require_login
async def list_engines() -> Response:
    # Only the local registry exists until P11; the target still validates the id.
    resolve_machine_target(parse_query(EnginesQuery, request.args).machine_id)
    registry: EngineRegistry = current_app.extensions["lab_engines"]
    items = [
        EngineRead.from_domain(spec, installed=registry.is_installed(spec.name))
        for spec in registry.specs()
    ]
    body = EngineList(items=items, total=len(items))
    return jsonify(body.model_dump(by_alias=True, mode="json"))
