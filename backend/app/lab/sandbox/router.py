"""HTTP route for the D3 container sandbox status."""

from __future__ import annotations

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import require_login
from app.core.schemas import parse_query
from app.lab.machines.target import resolve_machine_target
from app.lab.sandbox.schemas import SandboxQuery, SandboxStatusRead
from app.lab.sandbox.service import Sandbox

blueprint = Blueprint("lab_sandbox", __name__, url_prefix="/api/lab")


@blueprint.get("/sandbox")
@require_login
async def get_sandbox_status() -> Response:
    """Report whether the D3 container sandbox is ready on the chosen machine."""
    resolve_machine_target(parse_query(SandboxQuery, request.args).machine_id)
    sandbox: Sandbox = current_app.extensions["lab_sandbox"]
    status = sandbox.status()
    return jsonify(SandboxStatusRead.from_domain(status).model_dump(by_alias=True))
