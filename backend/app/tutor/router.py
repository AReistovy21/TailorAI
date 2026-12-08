"""HTTP routes of the tutor chat."""

import asyncio
import json
from collections.abc import AsyncGenerator, AsyncIterator, Callable, Iterator

from flask import Blueprint, Response, current_app, request, stream_with_context

from app.core.ai_settings.service import get_api_key, read_settings
from app.core.auth.guard import current_user, require_login
from app.core.crypto import TokenCipher
from app.core.errors import ConflictError
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.tutor import service, turn
from app.tutor.model import ChatModel
from app.tutor.schemas import (
    ChatCreate,
    ChatDetail,
    ChatList,
    ChatRead,
    CitationRead,
    MessageCreate,
    MessageRead,
)

blueprint = Blueprint("tutor", __name__, url_prefix="/api/lab/tutor")


def _json(
    model: ChatRead | ChatList | ChatDetail, status: int = 200
) -> tuple[Response, int]:
    return Response(
        model.model_dump_json(by_alias=True), mimetype="application/json"
    ), status


@blueprint.post("/chats")
@require_login
async def create_chat() -> tuple[Response, int]:
    data = parse(ChatCreate, request.get_json(silent=True) or {}, "body")
    async with get_core_session() as session:
        chat = await service.create_chat(session, current_user().user_id, data.title)
    return _json(ChatRead.model_validate(chat), 201)


@blueprint.get("/chats")
@require_login
async def list_chats() -> tuple[Response, int]:
    page = parse_query(PageQuery, request.args)
    async with get_core_session() as session:
        chats, total = await service.list_chats(
            session, current_user().user_id, page.limit, page.offset
        )
    return _json(
        ChatList(items=[ChatRead.model_validate(c) for c in chats], total=total)
    )


@blueprint.get("/chats/<chatId>")
@require_login
async def get_chat(chatId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    async with get_core_session() as session:
        chat = await service.get_chat(
            session, current_user().user_id, parse_uuid(chatId, "chatId")
        )
        rows = service.visible(await service.list_messages(session, chat.id))
    messages = [
        MessageRead(
            id=r.id,
            role="user" if r.role == "user" else "assistant",
            content=r.content,
            citations=[
                CitationRead.model_validate(c) for c in r.data.get("citations", [])
            ],
            created_at=r.created_at,
        )
        for r in rows
    ]
    return _json(
        ChatDetail.model_validate(
            {**ChatRead.model_validate(chat).model_dump(), "messages": messages}
        )
    )


@blueprint.delete("/chats/<chatId>")
@require_login
async def delete_chat(chatId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    async with get_core_session() as session:
        await service.delete_chat(
            session, current_user().user_id, parse_uuid(chatId, "chatId")
        )
    return "", 204


@blueprint.post("/chats/<chatId>/messages")
@require_login
async def send_message(chatId: str) -> Response:  # noqa: N803  # matches the contract
    chat_id = parse_uuid(chatId, "chatId")
    data = parse(MessageCreate, request.get_json(silent=True), "body")
    user_id = current_user().user_id
    cipher: TokenCipher | None = current_app.extensions["credentials_cipher"]
    async with get_core_session() as session:
        await service.get_chat(session, user_id, chat_id)
        prefs = await read_settings(session, cipher, user_id)
        key = (
            await get_api_key(session, cipher, user_id, prefs.provider)
            if prefs.provider
            else None
        )
        if not (prefs.provider and prefs.model and key):
            raise ConflictError(
                "ai_not_configured", "Choose a provider, a model and save its key first"
            )
        factory: Callable[[str, str, str], ChatModel] = current_app.extensions[
            "tutor_model_factory"
        ]
        model = factory(prefs.provider, prefs.model, key)
        await service.add_messages(
            session, user_id, chat_id, [("user", data.content, {})]
        )
        messages = service.history(await service.list_messages(session, chat_id))
    events = turn.run_turn(model, user_id, chat_id, messages)
    return Response(
        stream_with_context(_sse(events)),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _sse(events: AsyncIterator[turn.Event]) -> Iterator[str]:
    """Drive the async turn from the sync WSGI body, one event at a time."""
    gen: AsyncGenerator[turn.Event] = events  # type: ignore[assignment]  # run_turn is an async generator
    loop = asyncio.new_event_loop()
    try:
        while True:
            try:
                name, payload = loop.run_until_complete(gen.__anext__())
            except StopAsyncIteration:
                return
            yield f"event: {name}\ndata: {json.dumps(payload)}\n\n"
    finally:
        loop.run_until_complete(gen.aclose())
        loop.close()
