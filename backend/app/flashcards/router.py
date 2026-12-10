"""HTTP routes of the flashcards."""

from collections.abc import Callable
from pathlib import Path

from flask import Blueprint, Response, current_app, request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_settings.deps import user_ai
from app.core.auth.guard import current_user, require_login
from app.core.schemas import parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.flashcards import service
from app.flashcards.schemas import (
    DeckSummaryList,
    FlashcardCreate,
    FlashcardList,
    FlashcardPatch,
    FlashcardRead,
    GenerateBody,
    GenerateResult,
    ListQuery,
    ReviewBody,
)
from app.tutor.model import ChatModel

blueprint = Blueprint("flashcards", __name__, url_prefix="/api/lab/flashcards")


def _json(model: BaseModel, status: int = 200) -> tuple[Response, int]:
    return Response(
        model.model_dump_json(by_alias=True), mimetype="application/json"
    ), status


async def _user_model(session: AsyncSession) -> ChatModel:
    """The model of the user's saved provider, key and preference."""
    ai = await user_ai(session)
    factory: Callable[[str, str, str | None], ChatModel] = current_app.extensions[
        "tutor_model_factory"
    ]
    return factory(ai.provider, ai.model, ai.key)


@blueprint.get("")
@require_login
async def list_cards() -> tuple[Response, int]:
    q = parse_query(ListQuery, request.args)
    async with get_core_session() as session:
        cards, total = await service.list_cards(
            session,
            current_user().user_id,
            q.limit,
            q.offset,
            q.area_folder_id,
            q.due,
        )
    return _json(
        FlashcardList(
            items=[FlashcardRead.model_validate(c) for c in cards], total=total
        )
    )


@blueprint.get("/summary")
@require_login
async def summary() -> tuple[Response, int]:
    async with get_core_session() as session:
        items = await service.summary(session, current_user().user_id)
    return _json(DeckSummaryList(items=items))


@blueprint.post("")
@require_login
async def create_card() -> tuple[Response, int]:
    data = parse(FlashcardCreate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        card = await service.create_card(session, current_user().user_id, data)
        return _json(FlashcardRead.model_validate(card), 201)


@blueprint.post("/generate")
@require_login
async def generate() -> tuple[Response, int]:
    data = parse(GenerateBody, request.get_json(silent=True), "body")
    data_dir: Path = current_app.extensions["data_dir"]
    async with get_core_session() as session:
        model = await _user_model(session)
        cards = await service.generate(
            session, current_user().user_id, data, model, data_dir
        )
        return _json(
            GenerateResult(
                created=len(cards),
                items=[FlashcardRead.model_validate(c) for c in cards],
            ),
            201,
        )


@blueprint.patch("/<cardId>")
@require_login
async def update_card(cardId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    data = parse(FlashcardPatch, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        card = await service.update_card(
            session, current_user().user_id, parse_uuid(cardId, "id"), data
        )
        return _json(FlashcardRead.model_validate(card))


@blueprint.delete("/deck")
@require_login
async def delete_deck() -> tuple[str, int]:
    raw = request.args.get("areaFolderId", "")
    area = None if raw == "none" else parse_uuid(raw, "areaFolderId")
    async with get_core_session() as session:
        await service.delete_deck(session, current_user().user_id, area)
    return "", 204


@blueprint.delete("/<cardId>")
@require_login
async def delete_card(cardId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    async with get_core_session() as session:
        await service.delete_card(
            session, current_user().user_id, parse_uuid(cardId, "id")
        )
    return "", 204


@blueprint.post("/<cardId>/review")
@require_login
async def review_card(cardId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    data = parse(ReviewBody, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        card = await service.review_card(
            session, current_user().user_id, parse_uuid(cardId, "id"), data.grade
        )
        return _json(FlashcardRead.model_validate(card))
