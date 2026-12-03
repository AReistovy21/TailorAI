"""HTTP routes of calibration sets."""

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.schemas import PageQuery, parse, parse_query
from app.lab.quantization.calibration import service
from app.lab.quantization.calibration.schemas import CalibrationSetCreate

blueprint = Blueprint("lab_calibration", __name__, url_prefix="/api/lab")


def _lab_maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


@blueprint.get("/calibration-sets")
@require_login
async def list_calibration_sets() -> Response:
    query = parse_query(PageQuery, request.args)
    async with _lab_maker()() as session:
        body = await service.list_sets(
            session, current_user().user_id, query.limit, query.offset
        )
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.post("/calibration-sets")
@require_login
async def create_calibration_set() -> tuple[Response, int]:
    data = parse(CalibrationSetCreate, request.get_json(silent=True), "body")
    async with _lab_maker()() as session:
        body = await service.create_set(
            session,
            current_app.extensions["lab_data_dir"],
            current_user().user_id,
            data.profile,
            data.domain_share,
        )
    return jsonify(body.model_dump(by_alias=True, mode="json")), 201
