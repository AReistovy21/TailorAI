"""HTTP routes for Suite authentication log retention and GDPR requests."""

from flask import Blueprint, Response, current_app, jsonify, request
from pydantic import BaseModel

from app.core.schemas import PageQuery, parse, parse_query
from app.core.sessions import SESSION_COOKIE, SessionStore
from app.db.suite import get_suite_session
from app.suite.access.decorators import (
    current_suite_user,
    require_login,
    require_permission,
)
from app.suite.privacy import service
from app.suite.privacy.schemas import (
    AuthLogList,
    AuthLogRead,
    PurgeRequest,
    PurgeResult,
)

blueprint = Blueprint("suite_privacy", __name__, url_prefix="/api/suite/privacy")


def _json(model: BaseModel, status: int = 200) -> tuple[Response, int]:
    return jsonify(model.model_dump(mode="json", by_alias=True)), status


@blueprint.get("/auth-logs")
@require_permission("users:manage")
async def list_auth_logs() -> tuple[Response, int]:
    page = parse_query(PageQuery, request.args)
    async with get_suite_session() as session:
        rows, total = await service.list_auth_logs(session, page.limit, page.offset)
        items = [AuthLogRead.model_validate(row) for row in rows]
    return _json(
        AuthLogList(
            items=items, total=total, retention_days=service.DEFAULT_RETENTION_DAYS
        )
    )


@blueprint.post("/auth-logs/purge")
@require_permission("users:manage")
async def purge_auth_logs() -> tuple[Response, int]:
    raw = request.get_json(silent=True)
    data = PurgeRequest() if raw is None else parse(PurgeRequest, raw, "body")
    async with get_suite_session() as session:
        deleted = await service.purge_expired_auth_logs(session, data.retention_days)
    return _json(PurgeResult(deleted_count=deleted, retention_days=data.retention_days))


@blueprint.get("/me/export")
@require_login
async def export_my_data() -> tuple[Response, int]:
    principal = current_suite_user()
    async with get_suite_session() as session:
        user, keys, logs = await service.export_user_data(session, principal.user_id)
        payload = service.build_export_payload(user, keys, logs)
    return jsonify(payload), 200


@blueprint.delete("/me")
@require_login
async def delete_my_account() -> tuple[Response, int]:
    principal = current_suite_user()
    store: SessionStore = current_app.extensions["suite_session_store"]
    async with get_suite_session() as session:
        await service.delete_own_account(session, store, principal.user_id)
    response = Response(status=204)
    response.delete_cookie(SESSION_COOKIE)
    return response, 204
