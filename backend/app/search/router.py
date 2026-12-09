"""HTTP route of the unified search."""

from flask import Blueprint, Response, current_app, request

from app.core.auth.guard import current_user, require_login
from app.core.crypto import TokenCipher
from app.core.schemas import parse_query
from app.db.core import get_core_session
from app.drive.client import DriveConfig, DriveHttp
from app.search import service
from app.search.schemas import SearchParams

blueprint = Blueprint("search", __name__, url_prefix="/api/lab/search")


@blueprint.get("")
@require_login
async def search() -> tuple[Response, int]:
    params = parse_query(SearchParams, request.args)
    config: DriveConfig | None = current_app.extensions["drive_config"]
    http: DriveHttp = current_app.extensions["drive_http"]
    cipher: TokenCipher | None = current_app.extensions["credentials_cipher"]
    async with get_core_session() as session:
        result = await service.search(
            session,
            cipher,
            config,
            http,
            current_user().user_id,
            current_app.extensions["data_dir"],
            params,
        )
    return Response(
        result.model_dump_json(by_alias=True), mimetype="application/json"
    ), 200
