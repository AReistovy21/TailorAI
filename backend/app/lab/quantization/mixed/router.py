"""HTTP routes for mixed precision planning."""

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.schemas import parse
from app.lab.quantization.mixed import service
from app.lab.quantization.mixed.schemas import MixedPlanCreate

blueprint = Blueprint("lab_mixed_plans", __name__, url_prefix="/api/lab")


def _lab_maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


@blueprint.post("/mixed-plans")
@require_login
async def create_mixed_plan() -> Response:
    """Propose per-tensor bit overrides from a stored layer analysis."""
    data = parse(MixedPlanCreate, request.get_json(silent=True), "body")
    async with _lab_maker()() as session:
        plan = await service.create_mixed_plan(session, current_user().user_id, data)
    return jsonify(plan.model_dump(by_alias=True, mode="json"))
