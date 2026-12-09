"""HTTP routes of the Google Calendar connection."""

from urllib.parse import urlencode

from flask import Blueprint, Response, current_app, request

from app.core.auth.guard import current_user, require_login
from app.core.auth.oauth_service import STATE_TTL_SECONDS
from app.core.auth.stores import LoginStore
from app.core.crypto import TokenCipher
from app.core.errors import DomainError, ServiceUnavailableError
from app.core.provider_credentials.service import require_cipher
from app.core.schemas import ApiModel
from app.db.core import get_core_session
from app.drive.client import DriveConfig, DriveHttp
from app.drive.schemas import AuthUrl
from app.gcal import service

blueprint = Blueprint("calendar", __name__, url_prefix="/api/lab/calendar")

STATE_COOKIE = "calendar_oauth_state"
_COOKIE_PATH = "/api/lab/calendar"


def _json(model: ApiModel, status: int = 200) -> tuple[Response, int]:
    return (
        Response(model.model_dump_json(by_alias=True), mimetype="application/json"),
        status,
    )


def _optional_config() -> DriveConfig | None:
    config: DriveConfig | None = current_app.extensions["calendar_config"]
    return config


def _config() -> DriveConfig:
    config = _optional_config()
    if config is None:
        raise ServiceUnavailableError(
            "calendar_not_configured",
            "Google Calendar is not configured on this server",
        )
    return config


def _http() -> DriveHttp:
    http: DriveHttp = current_app.extensions["drive_http"]
    return http


def _cipher() -> TokenCipher | None:
    cipher: TokenCipher | None = current_app.extensions["credentials_cipher"]
    return cipher


def _store() -> LoginStore:
    store: LoginStore = current_app.extensions["session_store"]
    return store


@blueprint.get("/status")
@require_login
async def get_status() -> tuple[Response, int]:
    async with get_core_session() as session:
        return _json(
            await service.status(
                session,
                _cipher(),
                current_user().user_id,
                _optional_config() is not None,
            )
        )


@blueprint.post("/connect")
@require_login
async def connect() -> tuple[Response, int]:
    config = _config()
    require_cipher(_cipher())
    url, state = service.start_connect(_store(), config, current_user().user_id)
    response, status = _json(AuthUrl(authorization_url=url))
    response.set_cookie(
        STATE_COOKIE,
        state,
        max_age=STATE_TTL_SECONDS,
        path=_COOKIE_PATH,
        httponly=True,
        secure=request.is_secure,
        samesite="Lax",
    )
    return response, status


@blueprint.get("/callback")
@require_login
async def callback() -> Response:
    try:
        config = _config()
        async with get_core_session() as session:
            await service.finish_connect(
                session,
                _store(),
                _cipher(),
                config,
                _http(),
                current_user().user_id,
                code=request.args.get("code"),
                state=request.args.get("state"),
                cookie_state=request.cookies.get(STATE_COOKIE),
                provider_error=request.args.get("error"),
            )
        query = urlencode({"calendar": "connected"})
    except DomainError as error:
        query = urlencode({"calendar": "error", "code": error.code})
    origin: str = current_app.extensions["frontend_origin"]
    response = Response(status=302, headers={"Location": f"{origin}/settings?{query}"})
    response.delete_cookie(STATE_COOKIE, path=_COOKIE_PATH)
    return response


@blueprint.delete("")
@require_login
async def disconnect() -> tuple[str, int]:
    async with get_core_session() as session:
        await service.disconnect(session, _cipher(), _http(), current_user().user_id)
    return "", 204


@blueprint.post("/sync")
@require_login
async def sync() -> tuple[Response, int]:
    config = _config()
    async with get_core_session() as session:
        result = await service.sync(
            session, _cipher(), config, _http(), current_user().user_id
        )
    return _json(result)
