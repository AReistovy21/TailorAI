"""HTTP routes of the Google Drive connection and sync."""

from pathlib import Path
from urllib.parse import urlencode

from flask import Blueprint, Response, current_app, request

from app.core.auth.guard import current_user, require_login
from app.core.auth.oauth_service import STATE_TTL_SECONDS
from app.core.auth.stores import LoginStore
from app.core.crypto import TokenCipher
from app.core.errors import DomainError, ServiceUnavailableError
from app.core.jobs.runner import JobRunner
from app.core.provider_credentials.service import require_cipher
from app.core.schemas import ApiModel, parse
from app.db.core import get_core_session
from app.drive import live, service
from app.drive import vault as drive_vault
from app.drive.client import DriveConfig, DriveHttp
from app.drive.schemas import (
    AuthUrl,
    DriveTextSave,
    FolderPick,
    JobRef,
    VaultImportBody,
)
from app.drive.sync import make_handler
from app.files import vault

blueprint = Blueprint("drive", __name__, url_prefix="/api/lab/drive")

STATE_COOKIE = "drive_state"
_COOKIE_PATH = "/api/lab/drive"


def _json(model: ApiModel, status: int = 200) -> tuple[Response, int]:
    return (
        Response(model.model_dump_json(by_alias=True), mimetype="application/json"),
        status,
    )


def _optional_config() -> DriveConfig | None:
    config: DriveConfig | None = current_app.extensions["drive_config"]
    return config


def _config() -> DriveConfig:
    config = _optional_config()
    if config is None:
        raise ServiceUnavailableError(
            "drive_not_configured", "Google Drive is not configured on this server"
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


def _data_dir() -> Path:
    data_dir: Path = current_app.extensions["data_dir"]
    return data_dir


async def _status() -> tuple[Response, int]:
    async with get_core_session() as session:
        return _json(
            await service.status(
                session,
                _cipher(),
                current_user().user_id,
                _optional_config() is not None,
            )
        )


@blueprint.get("/status")
@require_login
async def get_status() -> tuple[Response, int]:
    return await _status()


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
        query = urlencode({"drive": "connected"})
    except DomainError as error:
        query = urlencode({"drive": "error", "code": error.code})
    origin: str = current_app.extensions["frontend_origin"]
    response = Response(status=302, headers={"Location": f"{origin}/settings?{query}"})
    response.delete_cookie(STATE_COOKIE, path=_COOKIE_PATH)
    return response


@blueprint.delete("")
@require_login
async def disconnect() -> tuple[str, int]:
    _config()
    async with get_core_session() as session:
        await service.disconnect(session, _cipher(), _http(), current_user().user_id)
    return "", 204


@blueprint.get("/folders")
@require_login
async def folders() -> tuple[Response, int]:
    config = _config()
    async with get_core_session() as session:
        page = await service.list_folders(
            session,
            _cipher(),
            config,
            _http(),
            current_user().user_id,
            request.args.get("parentId"),
            request.args.get("pageToken"),
        )
    return _json(page)


@blueprint.put("/folder")
@require_login
async def pick_folder() -> tuple[Response, int]:
    _config()
    data = parse(FolderPick, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        await service.pick_folder(
            session,
            _cipher(),
            current_user().user_id,
            _data_dir(),
            data.drive_id,
            data.name,
        )
    return await _status()


@blueprint.post("/sync")
@require_login
async def sync() -> tuple[Response, int]:
    config = _config()
    runner: JobRunner = current_app.extensions["jobs_runner"]
    user_id = current_user().user_id
    async with get_core_session() as session:
        job = await service.new_sync_job(session, _cipher(), runner, user_id)
    handler = make_handler(
        current_app.extensions["core_sessionmaker"],
        _cipher(),
        config,
        _http(),
        _data_dir(),
        user_id,
    )
    runner.submit(handler, job.id, job.machine_id)
    return _json(JobRef(job_id=job.id), 202)


@blueprint.get("/browse")
@require_login
async def browse() -> tuple[Response, int]:
    config = _config()
    async with get_core_session() as session:
        page = await live.browse(
            session,
            _cipher(),
            config,
            _http(),
            current_user().user_id,
            request.args.get("parentId"),
            request.args.get("pageToken"),
        )
    return _json(page)


@blueprint.get("/files/<drive_id>")
@require_login
async def file_detail(drive_id: str) -> tuple[Response, int]:
    config = _config()
    async with get_core_session() as session:
        found = await live.detail(
            session, _cipher(), config, _http(), current_user().user_id, drive_id
        )
    return _json(found)


@blueprint.get("/files/<drive_id>/content")
@require_login
async def file_content(drive_id: str) -> Response:
    config = _config()
    async with get_core_session() as session:
        stream, mime, cap = await live.open_content(
            session, _cipher(), config, _http(), current_user().user_id, drive_id
        )
    # The mime type comes from the allow-list, never from Drive or the file name.
    return Response(
        live.chunks(stream, cap),
        mimetype=mime,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "private, no-store",
        },
    )


@blueprint.get("/files/<drive_id>/text")
@require_login
async def file_text(drive_id: str) -> tuple[Response, int]:
    config = _config()
    async with get_core_session() as session:
        text = await live.read_text(
            session, _cipher(), config, _http(), current_user().user_id, drive_id
        )
    return _json(text)


@blueprint.put("/files/<drive_id>/text")
@require_login
async def save_text(drive_id: str) -> tuple[Response, int]:
    config = _config()
    data = parse(DriveTextSave, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        saved = await live.write_text(
            session,
            _cipher(),
            config,
            _http(),
            current_user().user_id,
            drive_id,
            data.text,
            data.base_version,
        )
    return _json(saved)


@blueprint.post("/vault-import")
@require_login
async def vault_import() -> tuple[Response, int]:
    config = _config()
    data = parse(VaultImportBody, request.get_json(silent=True), "body")
    user_id = current_user().user_id
    async with get_core_session() as session:
        await vault.check_parent(session, user_id, data.parent_id)
        read = await drive_vault.read_folder(
            session, _cipher(), config, _http(), user_id, data.folder_id
        )
        ocr = await vault.user_ocr(session, current_app.extensions["notes_ocr_factory"])
        result = await vault.import_vault(
            session, user_id, _data_dir(), data.parent_id, read.files, ocr
        )
    # the Drive skips come first: they happened first
    result = result.model_copy(update={"skipped": [*read.skipped, *result.skipped]})
    return _json(result, 201)
