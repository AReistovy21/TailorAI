"""HTTP routes of Tailor-Fit authentication."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.errors import NotAuthenticatedError
from app.core.schemas import parse
from app.core.sessions import SESSION_TTL_SECONDS
from app.db.suite import get_suite_session
from app.fit.auth import service
from app.fit.auth.csrf import (
    FIT_SESSION_COOKIE,
    delete_fit_session,
    issue_fit_token,
    load_fit_session,
    set_fit_anonymous_cookie,
)
from app.fit.auth.schemas import FitLoginRequest, FitSignupRequest, FitUserRead
from app.fit.models import FitUser
from app.suite.access.schemas import CsrfTokenRead
from app.suite.auth.service import LoginStore

blueprint = Blueprint("fit_auth", __name__, url_prefix="/api/fit/auth")


def _store() -> LoginStore:
    store: LoginStore = current_app.extensions["suite_session_store"]
    return store


def _user_response(user: FitUser, status: int = 200) -> tuple[Response, int]:
    response = jsonify(
        FitUserRead.model_validate(user).model_dump(mode="json", by_alias=True)
    )
    response.headers["Cache-Control"] = "no-store"
    return response, status


def _set_fit_cookie(response: Response, session_id: str) -> None:
    response.set_cookie(
        FIT_SESSION_COOKIE,
        session_id,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=request.is_secure,
        samesite="Lax",
    )


def _require_fit_session_user_id() -> tuple[str, object]:
    session_id = request.cookies.get(FIT_SESSION_COOKIE)
    data = load_fit_session(_store(), session_id)
    if data is None or session_id is None:
        raise NotAuthenticatedError("not_authenticated", "Sign in first")
    return session_id, data.user_id


@blueprint.get("/csrf")
async def get_csrf_token() -> Response:
    token, anonymous_id = issue_fit_token()
    response = jsonify(CsrfTokenRead(csrf_token=token).model_dump(by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    if anonymous_id is not None:
        set_fit_anonymous_cookie(response, anonymous_id)
    return response


@blueprint.post("/signup")
async def signup() -> tuple[Response, int]:
    data = parse(FitSignupRequest, request.get_json(silent=True), "body")
    async with get_suite_session() as session:
        user, session_id = await service.signup(session, _store(), data)
        response, status = _user_response(user, 201)
    _set_fit_cookie(response, session_id)
    return response, status


@blueprint.post("/login")
async def login() -> tuple[Response, int]:
    data = parse(FitLoginRequest, request.get_json(silent=True), "body")
    async with get_suite_session() as session:
        user, session_id = await service.login(
            session, _store(), data, request.remote_addr or "unknown"
        )
        response, status = _user_response(user, 200)
    _set_fit_cookie(response, session_id)
    return response, status


@blueprint.post("/logout")
async def logout() -> Response:
    session_id, _ = _require_fit_session_user_id()
    delete_fit_session(_store(), session_id)
    response = Response(status=204)
    response.delete_cookie(
        FIT_SESSION_COOKIE, httponly=True, secure=request.is_secure, samesite="Lax"
    )
    return response


@blueprint.get("/me")
async def get_me() -> tuple[Response, int]:
    session_id = request.cookies.get(FIT_SESSION_COOKIE)
    data = load_fit_session(_store(), session_id)
    if data is None:
        raise NotAuthenticatedError("not_authenticated", "Sign in first")
    async with get_suite_session() as session:
        user = await service.get_fit_user_by_id(session, data.user_id)
        if user is None:
            raise NotAuthenticatedError("not_authenticated", "Sign in first")
        return _user_response(user, 200)
