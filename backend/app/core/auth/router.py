"""HTTP routes of authentication."""

from functools import partial
from urllib.parse import urlencode

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import oauth_service, service
from app.core.auth.csrf import issue_token, set_anonymous_cookie
from app.core.auth.guard import current_user, require_login
from app.core.auth.models import User
from app.core.auth.oauth_providers import OAuthProvider
from app.core.auth.schemas import (
    ApproveUserRequest,
    CsrfTokenRead,
    ForgotPasswordRequest,
    LoginRequest,
    PendingUserList,
    PendingUserRead,
    ResendCodeRequest,
    ResetPasswordRequest,
    SignupPendingRead,
    SignupRequest,
    UserRead,
    VerifyEmailRequest,
)
from app.core.auth.stores import LoginStore
from app.core.errors import (
    NotAuthenticatedError,
    NotFoundError,
    PermissionDeniedError,
)
from app.core.mail import Mailer
from app.core.schemas import parse
from app.core.sessions import (
    SESSION_COOKIE,
    delete_session,
    load_session,
    session_ttl,
)
from app.db.core import get_core_session

blueprint = Blueprint("auth", __name__, url_prefix="/api/auth")


def _store() -> LoginStore:
    store: LoginStore = current_app.extensions["session_store"]
    return store


def _mailer() -> Mailer:
    mailer: Mailer = current_app.extensions["mailer"]
    return mailer


def _is_admin(user: User) -> bool:
    return user.email.lower() in current_app.extensions["admin_emails"]


def _on_pending() -> partial[None]:
    return partial(
        service.notify_admins,
        _store(),
        _mailer(),
        current_app.extensions["admin_emails"],
    )


def _user_response(user: User, status: int = 200) -> tuple[Response, int]:
    body = UserRead.model_validate(user).model_copy(
        update={"is_admin": _is_admin(user)}
    )
    response = jsonify(body.model_dump(mode="json", by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    return response, status


def _set_session_cookie(
    response: Response, session_id: str, remember: bool = False
) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        max_age=session_ttl(remember),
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
        user = await service.signup(
            session,
            _store(),
            _mailer(),
            data,
            current_app.extensions["signup_allowed_emails"],
        )
    pending = SignupPendingRead(email=user.email)
    response = jsonify(pending.model_dump(mode="json", by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    return response, 202


@blueprint.post("/verify-email")
async def verify_email() -> tuple[Response, int]:
    data = parse(VerifyEmailRequest, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        user, session_id = await service.verify_email(
            session,
            _store(),
            data,
            current_app.extensions["signup_requires_approval"],
            _on_pending(),
        )
        response, status = _user_response(user, 200)
    _set_session_cookie(response, session_id)
    return response, status


@blueprint.post("/resend-code")
async def resend_code() -> Response:
    data = parse(ResendCodeRequest, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        await service.resend_code(session, _store(), _mailer(), data.email)
    return Response(status=204)


@blueprint.post("/forgot-password")
async def forgot_password() -> Response:
    data = parse(ForgotPasswordRequest, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        await service.forgot_password(session, _store(), _mailer(), data.email)
    return Response(status=204)


@blueprint.post("/reset-password")
async def reset_password() -> Response:
    data = parse(ResetPasswordRequest, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        await service.reset_password(session, _store(), data)
    return Response(status=204)


OAUTH_STATE_COOKIE = "oauth_state"


def _oauth_provider(name: str) -> OAuthProvider:
    providers: dict[str, OAuthProvider] = current_app.extensions["oauth_providers"]
    provider = providers.get(name)
    if provider is None:
        raise NotFoundError("provider_not_found", "Unknown sign-in provider")
    return provider


def _redirect(url: str) -> Response:
    return Response(status=302, headers={"Location": url})


def _origin() -> str:
    origin: str = current_app.extensions["frontend_origin"]
    return origin


def _oauth_redirect_uri(name: str) -> str:
    # The browser talks to the frontend origin, which proxies /api to this server.
    return f"{_origin()}/api/auth/oauth/{name}/callback"


@blueprint.get("/providers")
async def list_providers() -> Response:
    providers: dict[str, OAuthProvider] = current_app.extensions["oauth_providers"]
    return jsonify({"providers": sorted(providers)})


@blueprint.get("/oauth/<provider>/start")
async def oauth_start(provider: str) -> Response:
    impl = _oauth_provider(provider)
    url, state = oauth_service.start_oauth(
        _store(), impl, provider, _oauth_redirect_uri(provider)
    )
    response = _redirect(url)
    response.set_cookie(
        OAUTH_STATE_COOKIE,
        state,
        max_age=oauth_service.STATE_TTL_SECONDS,
        httponly=True,
        secure=request.is_secure,
        samesite="Lax",
    )
    return response


@blueprint.get("/oauth/<provider>/callback")
async def oauth_callback(provider: str) -> Response:
    impl = _oauth_provider(provider)
    try:
        async with get_core_session() as session:
            _, session_id = await oauth_service.finish_oauth(
                session,
                _store(),
                impl,
                provider,
                _oauth_redirect_uri(provider),
                code=request.args.get("code"),
                state=request.args.get("state"),
                cookie_state=request.cookies.get(OAUTH_STATE_COOKIE),
                provider_error=request.args.get("error"),
                requires_approval=current_app.extensions["signup_requires_approval"],
                on_pending=_on_pending(),
            )
    except oauth_service.OAuthFlowError as error:
        query = urlencode({"error": error.code, "provider": provider})
        response = _redirect(f"{_origin()}/login?{query}")
    else:
        response = _redirect(f"{_origin()}/")
        _set_session_cookie(response, session_id)
    response.delete_cookie(OAUTH_STATE_COOKIE)
    return response


@blueprint.post("/login")
async def login() -> tuple[Response, int]:
    data = parse(LoginRequest, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        user, session_id = await service.login(
            session,
            _store(),
            data,
            request.remote_addr or "unknown",
            current_app.extensions["signup_requires_approval"],
        )
        response, status = _user_response(user, 200)
    _set_session_cookie(response, session_id, data.remember_me)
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


async def _require_admin(session: AsyncSession) -> None:
    user = await service.get_user_by_id(session, current_user().user_id)
    if user is None or not _is_admin(user):
        raise PermissionDeniedError("admin_only", "Only the owner can do this.")


@blueprint.get("/admin/pending")
@require_login
async def list_pending() -> Response:
    async with get_core_session() as session:
        await _require_admin(session)
        users = await service.list_pending(session)
    body = PendingUserList(
        items=[PendingUserRead(email=u.email, created_at=u.created_at) for u in users],
        total=len(users),
    )
    response = jsonify(body.model_dump(mode="json", by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    return response


@blueprint.post("/admin/approve")
@require_login
async def approve_user() -> Response:
    data = parse(ApproveUserRequest, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        await _require_admin(session)
        await service.approve_user(
            session, data.email, current_app.extensions["admin_emails"]
        )
    return Response(status=204)
