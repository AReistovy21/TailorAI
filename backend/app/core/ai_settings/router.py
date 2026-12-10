"""HTTP routes of the tutor's model settings."""

from collections.abc import Callable

from flask import Blueprint, Response, current_app, request

from app.core.ai_settings import service
from app.core.ai_settings.schemas import (
    PROVIDERS,
    AiKeyWrite,
    AiPreferenceWrite,
    AiProvider,
    AiSettingsRead,
)
from app.core.auth.guard import current_user, require_login
from app.core.cli_accounts import CliAccounts
from app.core.crypto import TokenCipher
from app.core.errors import NotFoundError
from app.core.provider_credentials.service import require_cipher
from app.core.schemas import parse
from app.db.core import get_core_session

blueprint = Blueprint("ai_settings", __name__, url_prefix="/api/lab/settings/ai")


def _cipher() -> TokenCipher | None:
    cipher: TokenCipher | None = current_app.extensions["credentials_cipher"]
    return cipher


def _body(settings: AiSettingsRead) -> Response:
    response = Response(
        settings.model_dump_json(by_alias=True), mimetype="application/json"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def _provider(name: str) -> AiProvider:
    for provider in PROVIDERS:
        if provider == name:
            return provider
    raise NotFoundError("ai_provider_not_found", "Unknown provider")


def _claude_code() -> bool:
    available: Callable[[], bool] = current_app.extensions["claude_code_available"]
    return available()


def _cli() -> CliAccounts | None:
    cli: CliAccounts | None = current_app.extensions.get("cli_accounts")
    return cli


async def _current() -> Response:
    async with get_core_session() as session:
        return _body(
            await service.read_settings(
                session, _cipher(), current_user().user_id, _claude_code(), _cli()
            )
        )


@blueprint.get("")
@require_login
async def get_settings() -> Response:
    return await _current()


@blueprint.put("/keys/<provider>")
@require_login
async def put_key(provider: str) -> Response:
    name = _provider(provider)
    data = parse(AiKeyWrite, request.get_json(silent=True), "body")
    cipher = require_cipher(_cipher())
    async with get_core_session() as session:
        await service.save_key(
            session, cipher, current_user().user_id, name, data.api_key
        )
    return await _current()


@blueprint.delete("/keys/<provider>")
@require_login
async def delete_key(provider: str) -> Response:
    name = _provider(provider)
    async with get_core_session() as session:
        await service.delete_key(session, _cipher(), current_user().user_id, name)
    return await _current()


async def _save_preference(ocr: bool) -> Response:
    data = parse(AiPreferenceWrite, request.get_json(silent=True), "body")
    cipher = require_cipher(_cipher())
    async with get_core_session() as session:
        await service.save_preference(
            session,
            cipher,
            current_user().user_id,
            data.provider,
            data.model,
            _claude_code(),
            ocr,
            _cli(),
        )
    return await _current()


@blueprint.put("/preference")
@require_login
async def put_preference() -> Response:
    return await _save_preference(ocr=False)


@blueprint.put("/ocr")
@require_login
async def put_ocr() -> Response:
    return await _save_preference(ocr=True)
