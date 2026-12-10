"""HTTP routes of the tutor chat."""

import asyncio
import json
from collections.abc import AsyncGenerator, AsyncIterator, Callable, Iterator
from typing import Any

from flask import Blueprint, Response, current_app, request, stream_with_context

from app.core.ai_settings.deps import user_ai, user_ai_choice
from app.core.auth.guard import current_user, require_login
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
    QuestionRead,
    ResearchPlan,
    ResearchPlanInput,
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
            question=QuestionRead.model_validate(r.data["question"])
            if "question" in r.data
            else None,
            plan=ResearchPlan.model_validate(r.data["plan"])
            if "plan" in r.data
            else None,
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
    async with get_core_session() as session:
        await service.get_chat(session, user_id, chat_id)
        ai = (
            await user_ai_choice(session, data.model.provider, data.model.model)
            if data.model
            else await user_ai(session)
        )
        factory: Callable[..., ChatModel] = current_app.extensions[
            "tutor_model_factory"
        ]
        service.check_mode(data.mode, ai.provider)
        extra: dict[str, str | bool] = {"effort": data.effort} if data.effort else {}
        if data.mode == "explain":
            extra["web"] = True
        model = factory(ai.provider, ai.model, ai.key, **extra)
        if data.answer:
            await service.answer_question(session, user_id, chat_id, data.answer)
        else:
            await service.add_messages(
                session, user_id, chat_id, [("user", data.content or "", {})]
            )
        messages = service.history(await service.list_messages(session, chat_id))
    events = turn.run_turn(
        model, user_id, chat_id, messages, current_app.extensions["data_dir"], data.mode
    )
    return Response(
        stream_with_context(_sse(events)),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@blueprint.put("/chats/<chatId>/plans/<planId>")
@require_login
async def update_plan(chatId: str, planId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    chat_id, plan_id = parse_uuid(chatId, "chatId"), parse_uuid(planId, "planId")
    data = parse(ResearchPlanInput, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        plan = await service.update_plan(
            session,
            current_user().user_id,
            chat_id,
            plan_id,
            data.title,
            data.goal,
            [s.question for s in data.steps],
        )
    return _plan(plan)


@blueprint.post("/chats/<chatId>/plans/<planId>/approve")
@require_login
async def approve_plan(chatId: str, planId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    chat_id, plan_id = parse_uuid(chatId, "chatId"), parse_uuid(planId, "planId")
    async with get_core_session() as session:
        plan = await service.approve_plan(
            session, current_user().user_id, chat_id, plan_id
        )
    return _plan(plan)


def _plan(plan: dict[str, Any]) -> tuple[Response, int]:
    return Response(
        ResearchPlan.model_validate(plan).model_dump_json(by_alias=True),
        mimetype="application/json",
    ), 200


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
