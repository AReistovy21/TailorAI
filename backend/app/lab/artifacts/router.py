"""HTTP route of quantized artifacts."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.schemas import PageQuery, parse_query
from app.lab.artifacts import service
from app.lab.artifacts.schemas import ArtifactList, ArtifactRead

blueprint = Blueprint("lab_artifacts", __name__, url_prefix="/api/lab/artifacts")


@blueprint.get("")
@require_login
async def list_artifacts() -> Response:
    query = parse_query(PageQuery, request.args)
    maker = current_app.extensions.get("lab_sessionmaker")
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    async with maker() as session:
        rows, total = await service.list_artifacts(
            session, current_user().user_id, query.limit, query.offset
        )
    body = ArtifactList(
        items=[ArtifactRead.model_validate(r, from_attributes=True) for r in rows],
        total=total,
    )
    return jsonify(body.model_dump(by_alias=True, mode="json"))
