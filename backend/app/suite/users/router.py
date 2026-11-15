"""HTTP routes of Suite user management."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.core.sessions import SessionStore
from app.core.settings import Settings
from app.db.suite import get_suite_session
from app.suite.access.decorators import current_suite_user, require_permission
from app.suite.invitations.service import ensure_seat_available
from app.suite.users import service
from app.suite.users.schemas import UserCreate, UserList, UserRead, UserUpdate

blueprint = Blueprint("suite_users", __name__, url_prefix="/api/suite")
USERS_MANAGE = "users:manage"


@blueprint.get("/users")
@require_permission(USERS_MANAGE)
async def list_users() -> Response:
    page = parse_query(PageQuery, request.args)
    async with get_suite_session() as session:
        rows, total = await service.list_users(session, page.limit, page.offset)
        items = [UserRead.from_user(user) for user in rows]
        payload = UserList(items=items, total=total).model_dump(
            mode="json", by_alias=True
        )
        return jsonify(payload)


@blueprint.post("/users")
@require_permission(USERS_MANAGE)
async def create_user() -> tuple[Response, int]:
    data = parse(UserCreate, request.get_json(silent=True), "body")
    settings: Settings = current_app.extensions["suite_settings"]
    async with get_suite_session() as session:
        if data.is_active:
            await ensure_seat_available(session, settings.max_users)
        user = await service.create_user(session, data)
        return (
            jsonify(UserRead.from_user(user).model_dump(mode="json", by_alias=True)),
            201,
        )


@blueprint.patch("/users/<userId>")
@require_permission(USERS_MANAGE)
async def update_user(userId: str) -> Response:  # noqa: N803  # matches the contract
    user_id = parse_uuid(userId, "userId")
    data = parse(UserUpdate, request.get_json(silent=True), "body")
    store: SessionStore = current_app.extensions["suite_session_store"]
    async with get_suite_session() as session:
        user = await service.update_user(
            session, store, current_suite_user().user_id, user_id, data
        )
        return jsonify(UserRead.from_user(user).model_dump(mode="json", by_alias=True))
