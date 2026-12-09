"""HTTP routes of the file tags."""

from collections.abc import Callable
from pathlib import Path

from flask import Blueprint, Response, current_app, request
from pydantic import BaseModel

from app.core.ai_settings.deps import user_ai
from app.core.auth.guard import current_user, require_login
from app.core.schemas import parse, parse_uuid
from app.db.core import get_core_session
from app.tags import service
from app.tags.schemas import TagList, TagsBody
from app.tutor.model import ChatModel

blueprint = Blueprint("tags", __name__, url_prefix="/api/lab")


def _json(model: BaseModel) -> tuple[Response, int]:
    return Response(
        model.model_dump_json(by_alias=True), mimetype="application/json"
    ), 200


@blueprint.get("/tags")
@require_login
async def list_tags() -> tuple[Response, int]:
    async with get_core_session() as session:
        items = await service.list_tags(session, current_user().user_id)
    return _json(TagList(items=items))


@blueprint.put("/files/<entryId>/tags")
@require_login
async def set_tags(entryId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    entry_id = parse_uuid(entryId, "entryId")
    data = parse(TagsBody, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        result = await service.set_tags(
            session, current_user().user_id, entry_id, data.tags
        )
    return _json(result)


@blueprint.post("/files/<entryId>/tags/suggest")
@require_login
async def suggest(entryId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    entry_id = parse_uuid(entryId, "entryId")
    data_dir: Path = current_app.extensions["data_dir"]
    async with get_core_session() as session:
        user_id = current_user().user_id
        await service.get_taggable(session, user_id, entry_id)  # 404 before 409
        ai = await user_ai(session)
        factory: Callable[[str, str, str | None], ChatModel] = current_app.extensions[
            "tutor_model_factory"
        ]
        result = await service.suggest(
            session, user_id, data_dir, entry_id, factory(ai.provider, ai.model, ai.key)
        )
    return _json(result)
