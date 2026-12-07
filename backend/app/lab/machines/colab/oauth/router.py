"""HTTP routes for one-time Google Colab OAuth consent and disconnection."""

import logging
from collections.abc import Callable
from datetime import datetime

from flask import Blueprint, Flask, Response, current_app, jsonify, request

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.hf_token.crypto import TokenCipher
from app.core.sessions import SessionStore
from app.core.settings import Settings
from app.db.core import get_core_session
from app.lab.machines.colab.oauth import service
from app.lab.machines.colab.oauth.schemas import (
    ColabOAuthStartResponse,
    ColabOAuthStatusResponse,
)
from app.lab.machines.colab.oauth.service import (
    ColabOAuthConfig,
    GoogleOAuthClient,
    UrllibGoogleOAuthClient,
)

blueprint = Blueprint(
    "lab_colab_oauth",
    __name__,
    url_prefix="/api/lab/machines/providers/colab/oauth",
)

logger = logging.getLogger(__name__)


def register_colab_oauth(app: Flask, settings: Settings) -> None:
    """Wire Google Colab OAuth config, HTTP client, and routes onto `app`."""
    client_id = (settings.colab_oauth_client_id or "").strip()
    client_secret = (settings.colab_oauth_client_secret or "").strip()
    if client_id and client_secret:
        config: ColabOAuthConfig | None = ColabOAuthConfig(
            client_id=client_id,
            client_secret=client_secret,
        )
        client: GoogleOAuthClient | None = UrllibGoogleOAuthClient(
            client_id=client_id,
            client_secret=client_secret,
        )
    else:
        config = None
        client = None
    app.extensions["colab_oauth_config"] = config
    app.extensions["colab_oauth_client"] = client
    app.register_blueprint(blueprint)


def _require_config() -> ColabOAuthConfig:
    config: ColabOAuthConfig | None = current_app.extensions.get("colab_oauth_config")
    if config is None:
        raise ServiceUnavailableError(
            "colab_oauth_not_configured",
            "Google Colab OAuth is not configured on this server.",
        )
    return config


def _require_client() -> GoogleOAuthClient:
    client: GoogleOAuthClient | None = current_app.extensions.get("colab_oauth_client")
    if client is None:
        raise ServiceUnavailableError(
            "colab_oauth_not_configured",
            "Google Colab OAuth is not configured on this server.",
        )
    return client


def _store() -> SessionStore:
    store: SessionStore = current_app.extensions["session_store"]
    return store


def _cipher() -> TokenCipher | None:
    cipher: TokenCipher | None = current_app.extensions["hf_token_cipher"]
    return cipher


def _origin() -> str:
    origin: str = current_app.extensions["frontend_origin"]
    return origin


def _redirect_uri() -> str:
    return f"{_origin()}/api/lab/machines/providers/colab/oauth/callback"


def _now() -> Callable[[], datetime] | None:
    clock: Callable[[], datetime] | None = current_app.extensions.get("colab_oauth_now")
    return clock


def _redirect(url: str) -> Response:
    response = Response(status=302, headers={"Location": url})
    response.headers["Cache-Control"] = "no-store"
    return response


@blueprint.post("/start")
@require_login
async def start_oauth() -> Response:
    config = _require_config()
    url = service.start_colab_oauth(
        _store(),
        config,
        current_user().user_id,
        _redirect_uri(),
        now=_now(),
    )
    body = ColabOAuthStartResponse(authorization_url=url)
    response = jsonify(body.model_dump(by_alias=True, mode="json"))
    response.headers["Cache-Control"] = "no-store"
    return response


@blueprint.get("/callback")
@require_login
async def oauth_callback() -> Response:
    user_id = current_user().user_id
    config: ColabOAuthConfig | None = current_app.extensions.get("colab_oauth_config")
    oauth_client: GoogleOAuthClient | None = current_app.extensions.get(
        "colab_oauth_client"
    )
    if config is None or oauth_client is None:
        logger.warning(
            "Colab OAuth callback received while not configured for user %s", user_id
        )
        return _redirect(f"{_origin()}/machines?colab=error")
    try:
        async with get_core_session() as session:
            await service.finish_colab_oauth(
                session,
                _store(),
                _cipher(),
                oauth_client,
                user_id,
                _redirect_uri(),
                code=request.args.get("code"),
                state=request.args.get("state"),
                provider_error=request.args.get("error"),
                required_scope=config.scope,
                now=_now(),
            )
    except service.ColabOAuthFlowError as err:
        logger.warning(
            "Colab OAuth callback failed for user %s: %s", user_id, err.reason
        )
        return _redirect(f"{_origin()}/machines?colab=error")
    except Exception as err:  # noqa: BLE001  # never show a JSON 500 to the browser
        logger.warning(
            "Colab OAuth callback failed unexpectedly for user %s (%s)",
            user_id,
            type(err).__name__,
        )
        return _redirect(f"{_origin()}/machines?colab=error")
    return _redirect(f"{_origin()}/machines?colab=connected")


@blueprint.get("/status")
@require_login
async def oauth_status() -> Response:
    _require_config()
    async with get_core_session() as session:
        connected = await service.is_colab_connected(
            session, _cipher(), current_user().user_id
        )
    body = ColabOAuthStatusResponse(connected=connected)
    response = jsonify(body.model_dump(by_alias=True, mode="json"))
    response.headers["Cache-Control"] = "no-store"
    return response


@blueprint.delete("")
@require_login
async def disconnect_oauth() -> Response:
    _require_config()
    oauth_client = _require_client()
    async with get_core_session() as session:
        await service.disconnect_colab(
            session, _cipher(), oauth_client, current_user().user_id
        )
    return Response(status=204)
