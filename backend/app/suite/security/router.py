"""HTTP routes for 2FA TOTP, security policy, GitHub OAuth, and Enterprise SSO."""

from flask import Blueprint, Response, current_app, jsonify, request
from pydantic import BaseModel

from app.core.schemas import parse
from app.core.sessions import SESSION_COOKIE, SessionStore
from app.core.settings import Settings
from app.db.suite import get_suite_session
from app.suite.access.decorators import current_suite_user, public, require_login
from app.suite.security import service
from app.suite.security.schemas import (
    GitHubOAuthRequest,
    SecurityPolicyRead,
    SsoLoginRequest,
    TotpCodeRequest,
    TotpSetupRead,
    TotpStatusRead,
)
from app.suite.users.schemas import UserRead

blueprint = Blueprint("suite_security", __name__, url_prefix="/api/suite/auth")


def _json(model: BaseModel, status: int = 200) -> tuple[Response, int]:
    return jsonify(model.model_dump(mode="json", by_alias=True)), status


def _settings() -> Settings:
    settings: Settings = current_app.extensions["suite_settings"]
    return settings


@blueprint.get("/security/policy")
@public
async def security_policy() -> tuple[Response, int]:
    settings = _settings()
    github_enabled = (
        not settings.air_gapped
        and current_app.extensions.get("github_oauth_client") is not None
    )
    sso_enabled = (
        not settings.air_gapped
        and current_app.extensions.get("sso_verifier") is not None
    )
    return _json(
        SecurityPolicyRead(
            air_gapped=settings.air_gapped,
            require_admin_2fa=settings.require_admin_2fa,
            github_oauth_enabled=github_enabled,
            sso_enabled=sso_enabled,
        )
    )


@blueprint.get("/2fa/status")
@require_login
async def totp_status() -> tuple[Response, int]:
    principal = current_suite_user()
    async with get_suite_session() as session:
        enabled, required, air_gapped = await service.get_totp_status(
            session, principal.user_id, _settings()
        )
    return _json(
        TotpStatusRead(enabled=enabled, required=required, air_gapped=air_gapped)
    )


@blueprint.post("/2fa/setup")
@require_login
async def totp_setup() -> tuple[Response, int]:
    principal = current_suite_user()
    async with get_suite_session() as session:
        secret, uri = await service.setup_totp(session, principal.user_id, _settings())
    return _json(TotpSetupRead(secret=secret, otpauth_uri=uri))


@blueprint.post("/2fa/verify")
@require_login
async def totp_verify() -> tuple[Response, int]:
    data = parse(TotpCodeRequest, request.get_json(silent=True), "body")
    principal = current_suite_user()
    async with get_suite_session() as session:
        await service.verify_and_enable_totp(
            session, principal.user_id, data.code, _settings()
        )
        enabled, required, air_gapped = await service.get_totp_status(
            session, principal.user_id, _settings()
        )
    return _json(
        TotpStatusRead(enabled=enabled, required=required, air_gapped=air_gapped)
    )


@blueprint.post("/2fa/disable")
@require_login
async def totp_disable() -> tuple[Response, int]:
    data = parse(TotpCodeRequest, request.get_json(silent=True), "body")
    principal = current_suite_user()
    async with get_suite_session() as session:
        await service.disable_totp(session, principal.user_id, data.code, _settings())
        enabled, required, air_gapped = await service.get_totp_status(
            session, principal.user_id, _settings()
        )
    return _json(
        TotpStatusRead(enabled=enabled, required=required, air_gapped=air_gapped)
    )


@blueprint.post("/oauth/github")
@public
async def github_oauth_login() -> Response:
    data = parse(GitHubOAuthRequest, request.get_json(silent=True), "body")
    store: SessionStore = current_app.extensions["suite_session_store"]
    client = current_app.extensions.get("github_oauth_client")
    async with get_suite_session() as session:
        user, session_id = await service.login_with_github(
            session,
            store,
            client,
            data.code,
            request.remote_addr or "unknown",
            _settings(),
        )
    response = jsonify(UserRead.from_user(user).model_dump(mode="json", by_alias=True))
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        httponly=True,
        secure=request.is_secure,
        samesite="Lax",
    )
    return response


@blueprint.post("/sso/login")
@public
async def sso_login() -> Response:
    data = parse(SsoLoginRequest, request.get_json(silent=True), "body")
    store: SessionStore = current_app.extensions["suite_session_store"]
    verifier = current_app.extensions.get("sso_verifier")
    async with get_suite_session() as session:
        user, session_id = await service.login_with_sso(
            session,
            store,
            verifier,
            data.assertion_token,
            request.remote_addr or "unknown",
            _settings(),
        )
    response = jsonify(UserRead.from_user(user).model_dump(mode="json", by_alias=True))
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        httponly=True,
        secure=request.is_secure,
        samesite="Lax",
    )
    return response
