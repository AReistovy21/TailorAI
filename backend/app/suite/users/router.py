"""HTTP routes of Suite user management."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.schemas import parse, parse_uuid
from app.core.sessions import SessionStore
from app.db.suite import get_suite_session
from app.suite.access.decorators import current_suite_user, require_permission
from app.suite.users import service
from app.suite.users.schemas import UserRead, UserUpdate

blueprint = Blueprint("suite_users", __name__, url_prefix="/api/suite")
USERS_MANAGE = "users:manage"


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
