"""HTTP routes of Suite login, logout and the current user."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.errors import NotAuthenticatedError
from app.core.schemas import parse
from app.core.sessions import SESSION_COOKIE, SESSION_TTL_SECONDS, delete_session
from app.db.suite import get_suite_session
from app.suite.access.decorators import current_suite_user, public, require_login
from app.suite.auth import service
from app.suite.auth.schemas import LoginRequest
from app.suite.users import service as users
from app.suite.users.models import User
from app.suite.users.schemas import UserRead

blueprint = Blueprint("suite_auth", __name__, url_prefix="/api/suite/auth")


def _store() -> service.LoginStore:
    store: service.LoginStore = current_app.extensions["suite_session_store"]
    return store


def _user_response(user: User) -> Response:
    response = jsonify(UserRead.from_user(user).model_dump(mode="json", by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    return response


@blueprint.post("/login")
@public
async def login() -> Response:
    data = parse(LoginRequest, request.get_json(silent=True), "body")
    async with get_suite_session() as session:
        user, session_id = await service.login(
            session, _store(), data, request.remote_addr or "unknown"
        )
        response = _user_response(user)
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=request.is_secure,
        samesite="Lax",
    )
    return response


@blueprint.post("/logout")
@require_login
async def logout() -> Response:
    session_id = request.cookies.get(SESSION_COOKIE)
    if session_id:
        delete_session(_store(), session_id)
    response = Response(status=204)
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=request.is_secure, samesite="Lax"
    )
    return response


@blueprint.get("/me")
@require_login
async def get_me() -> Response:
    async with get_suite_session() as session:
        user = await users.get_active_user_with_access(
            session, current_suite_user().user_id
        )
        if user is None:  # deactivated between the guard and this read
            raise NotAuthenticatedError("not_authenticated", "Sign in first")
        return _user_response(user)
