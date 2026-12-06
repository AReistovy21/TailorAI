"""HTTP routes of the Harness remote engine (`contracts/P12.11.openapi.json`)."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import current_user, require_login
from app.core.hf_token.crypto import TokenCipher
from app.core.schemas import parse
from app.db.core import get_core_session
from app.lab.harness_remote_engine import service
from app.lab.harness_remote_engine.schemas import RemoteEngineRead, RemoteEngineSave

blueprint = Blueprint(
    "lab_harness_remote_engine",
    __name__,
    url_prefix="/api/lab/harness/remote-engine",
)


def _cipher() -> TokenCipher | None:
    cipher: TokenCipher | None = current_app.extensions["hf_token_cipher"]
    return cipher


def _json(body: RemoteEngineRead) -> Response:
    response = jsonify(body.model_dump(by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    return response


@blueprint.get("")
@require_login
async def get_remote_engine() -> Response:
    async with get_core_session() as session:
        body = await service.get_status(session, _cipher(), current_user().user_id)
    return _json(body)


@blueprint.put("")
@require_login
async def save_remote_engine() -> Response:
    data = parse(RemoteEngineSave, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        body = await service.save(
            session,
            _cipher(),
            current_app.extensions["session_store"],
            current_app.extensions["lab_remote_engine_models"],
            current_user().user_id,
            data,
        )
    return _json(body)


@blueprint.delete("")
@require_login
async def delete_remote_engine() -> tuple[str, int]:
    async with get_core_session() as session:
        await service.delete(session, current_user().user_id)
    return "", 204
