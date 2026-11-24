"""HTTP routes of the user's Hugging Face token."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.hf_token import service
from app.core.hf_token.crypto import TokenCipher
from app.core.hf_token.schemas import HfTokenStatus, HfTokenWrite
from app.core.schemas import parse
from app.db.core import get_core_session

blueprint = Blueprint("hf_token", __name__, url_prefix="/api/auth/hf-token")


def _status(is_set: bool) -> Response:
    response = jsonify(HfTokenStatus(is_set=is_set).model_dump(by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    return response


@blueprint.get("")
@require_login
async def get_status() -> Response:
    async with get_core_session() as session:
        cipher: TokenCipher | None = current_app.extensions["hf_token_cipher"]
        return _status(await service.is_set(session, cipher, current_user().user_id))


@blueprint.put("")
@require_login
async def put_token() -> Response:
    data = parse(HfTokenWrite, request.get_json(silent=True), "body")
    cipher: TokenCipher | None = current_app.extensions["hf_token_cipher"]
    if cipher is None:
        raise ServiceUnavailableError(
            "hf_token_unavailable", "Saving a token is not configured on this server"
        )
    service.reserve_save(
        current_app.extensions["session_store"], current_user().user_id
    )
    async with get_core_session() as session:
        await service.save_token(
            session,
            cipher,
            current_app.extensions["hf_token_validator"],
            current_user().user_id,
            data.token,
        )
    return _status(True)


@blueprint.delete("")
@require_login
async def delete_token() -> Response:
    async with get_core_session() as session:
        await service.delete_token(session, current_user().user_id)
    return Response(status=204)
