"""HTTP routes for managing Suite API keys."""

from flask import Blueprint, Response, jsonify, request
from pydantic import BaseModel

from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.suite import get_suite_session
from app.suite.access.decorators import current_suite_user, require_login
from app.suite.api_keys import service
from app.suite.api_keys.schemas import ApiKeyCreate, ApiKeyList

blueprint = Blueprint("suite_api_keys", __name__, url_prefix="/api/suite")


def _json(model: BaseModel, status: int = 200) -> tuple[Response, int]:
    return jsonify(model.model_dump(mode="json", by_alias=True)), status


@blueprint.get("/api-keys")
@require_login
async def list_api_keys() -> tuple[Response, int]:
    page = parse_query(PageQuery, request.args)
    principal = current_suite_user()
    async with get_suite_session() as session:
        items, total = await service.list_api_keys(
            session, principal.user_id, page.limit, page.offset
        )
    return _json(ApiKeyList(items=items, total=total))


@blueprint.post("/api-keys")
@require_login
async def create_api_key() -> tuple[Response, int]:
    data = parse(ApiKeyCreate, request.get_json(silent=True), "body")
    principal = current_suite_user()
    async with get_suite_session() as session:
        created = await service.create_api_key(session, principal.user_id, data)
    return _json(created, 201)


@blueprint.delete("/api-keys/<keyId>")
@require_login
async def revoke_api_key(keyId: str) -> tuple[str, int]:  # noqa: N803
    key_id = parse_uuid(keyId, "keyId")
    principal = current_suite_user()
    async with get_suite_session() as session:
        await service.revoke_api_key(session, principal.user_id, key_id)
    return "", 204
