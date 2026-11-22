"""HTTP routes of authentication."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth import service
from app.core.auth.csrf import issue_token, set_anonymous_cookie
from app.core.auth.guard import require_login
from app.core.auth.models import User
from app.core.auth.schemas import (
    CsrfTokenRead,
    LoginRequest,
    ResendCodeRequest,
    SignupPendingRead,
    SignupRequest,
    UserRead,
    VerifyEmailRequest,
)
from app.core.auth.stores import LoginStore
from app.core.errors import NotAuthenticatedError
from app.core.mail import Mailer
from app.core.schemas import parse
from app.core.sessions import (
    SESSION_COOKIE,
    SESSION_TTL_SECONDS,
    delete_session,
    load_session,
)
from app.db.core import get_core_session

blueprint = Blueprint("auth", __name__, url_prefix="/api/auth")


def _store() -> LoginStore:
    store: LoginStore = current_app.extensions["session_store"]
    return store


def _mailer() -> Mailer:
    mailer: Mailer = current_app.extensions["mailer"]
    return mailer


def _user_response(user: User, status: int = 200) -> tuple[Response, int]:
    response = jsonify(
        UserRead.model_validate(user).model_dump(mode="json", by_alias=True)
    )
    response.headers["Cache-Control"] = "no-store"
    return response, status


def _set_session_cookie(response: Response, session_id: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=request.is_secure,
        samesite="Lax",
    )


@blueprint.get("/csrf")
async def get_csrf_token() -> Response:
    token, anonymous_id = issue_token()
    response = jsonify(CsrfTokenRead(csrf_token=token).model_dump(by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    if anonymous_id is not None:
        set_anonymous_cookie(response, anonymous_id)
    return response


@blueprint.post("/signup")
async def signup() -> tuple[Response, int]:
    data = parse(SignupRequest, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        user = await service.signup(session, _store(), _mailer(), data)
    pending = SignupPendingRead(email=user.email)
    response = jsonify(pending.model_dump(mode="json", by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    return response, 202


@blueprint.post("/verify-email")
async def verify_email() -> tuple[Response, int]:
    data = parse(VerifyEmailRequest, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        user, session_id = await service.verify_email(session, _store(), data)
        response, status = _user_response(user, 200)
    _set_session_cookie(response, session_id)
    return response, status


@blueprint.post("/resend-code")
async def resend_code() -> Response:
    data = parse(ResendCodeRequest, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        await service.resend_code(session, _store(), _mailer(), data.email)
    return Response(status=204)


@blueprint.post("/login")
async def login() -> tuple[Response, int]:
    data = parse(LoginRequest, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        user, session_id = await service.login(
            session, _store(), data, request.remote_addr or "unknown"
        )
        response, status = _user_response(user, 200)
    _set_session_cookie(response, session_id)
    return response, status


@blueprint.post("/logout")
@require_login  # also lets a session-less logout reach the guard (401) before CSRF
async def logout() -> Response:
    delete_session(_store(), request.cookies[SESSION_COOKIE])
    response = Response(status=204)
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=request.is_secure, samesite="Lax"
    )
    return response


@blueprint.get("/me")
async def get_me() -> tuple[Response, int]:
    session_id = request.cookies.get(SESSION_COOKIE)
    data = load_session(_store(), session_id)
    if data is None:
        raise NotAuthenticatedError("not_authenticated", "Sign in first")
    async with get_core_session() as session:
        user = await service.get_user_by_id(session, data.user_id)
        if user is None:
            raise NotAuthenticatedError("not_authenticated", "Sign in first")
        return _user_response(user, 200)
