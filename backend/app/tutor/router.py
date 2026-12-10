"""HTTP routes of the tutor chat."""

import asyncio
import json
import uuid
from collections.abc import AsyncGenerator, AsyncIterator, Callable, Iterator
from time import sleep
from typing import Any

from flask import Blueprint, Response, current_app, request, stream_with_context

from app.core.ai_settings.deps import user_ai, user_ai_choice
from app.core.auth.guard import current_user, require_login
from app.core.errors import ConflictError
from app.core.jobs import service as jobs
from app.core.jobs.models import Job, JobLog
from app.core.jobs.runner import JobRunner
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.files import service as files
from app.knowledge import scheduler
from app.tutor import followup, research, service, turn
from app.tutor.model import ChatModel
from app.tutor.schemas import (
    AppendedReport,
    AttachmentsInput,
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
    ResearchReport,
    ResearchStart,
    ResearchStarted,
)

blueprint = Blueprint("tutor", __name__, url_prefix="/api/lab/tutor")
POLL_SECONDS = 1.0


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
        all_rows = await service.list_messages(session, chat.id)
        await service.heal_plans(
            session,
            current_user().user_id,
            current_app.extensions["jobs_runner"],
            all_rows,
        )
        rows = service.visible(all_rows)
        plans = {
            r.id: await service.with_attachments(
                session, current_user().user_id, r.data["plan"]
            )
            for r in rows
            if "plan" in r.data
        }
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
            plan=ResearchPlan.model_validate(plans[r.id]) if r.id in plans else None,
            report=ResearchReport.model_validate(r.data["report"])
            if "report" in r.data
            else None,
            follow_up=bool(r.data.get("followUp")),
            appended=bool(r.data.get("appended")),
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
        data_dir = current_app.extensions["data_dir"]
        report = (
            await followup.load_report(session, user_id, chat_id, data_dir)
            if data.mode == "research"
            else None
        )
        extra: dict[str, str | bool] = {"effort": data.effort} if data.effort else {}
        if data.mode == "explain" or report is not None:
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
        model, user_id, chat_id, messages, data_dir, data.mode, report
    )
    return Response(
        stream_with_context(_sse(events)),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@blueprint.post("/chats/<chatId>/messages/<messageId>/append-to-report")
@require_login
async def append_to_report(chatId: str, messageId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    chat_id = parse_uuid(chatId, "chatId")
    message_id = parse_uuid(messageId, "messageId")
    user_id = current_user().user_id
    async with get_core_session() as session:
        entry = await followup.append_to_report(
            session, user_id, chat_id, message_id, current_app.extensions["data_dir"]
        )
        body = AppendedReport(
            file_id=entry.id,
            title=files.title_of(entry.name),
            updated_at=entry.updated_at,
        )
    scheduler.request_sync(user_id)
    return Response(
        body.model_dump_json(by_alias=True), mimetype="application/json"
    ), 200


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
        plan = await service.with_attachments(session, current_user().user_id, plan)
    return _plan(plan)


@blueprint.put("/chats/<chatId>/plans/<planId>/attachments")
@require_login
async def set_attachments(chatId: str, planId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    chat_id, plan_id = parse_uuid(chatId, "chatId"), parse_uuid(planId, "planId")
    data = parse(AttachmentsInput, request.get_json(silent=True), "body")
    user_id = current_user().user_id
    async with get_core_session() as session:
        plan = await service.set_attachments(
            session, user_id, chat_id, plan_id, data.entry_ids
        )
        plan = await service.with_attachments(session, user_id, plan)
    return _plan(plan)


@blueprint.post("/chats/<chatId>/plans/<planId>/approve")
@require_login
async def approve_plan(chatId: str, planId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    chat_id, plan_id = parse_uuid(chatId, "chatId"), parse_uuid(planId, "planId")
    async with get_core_session() as session:
        plan = await service.approve_plan(
            session, current_user().user_id, chat_id, plan_id
        )
        plan = await service.with_attachments(session, current_user().user_id, plan)
    return _plan(plan)


@blueprint.post("/chats/<chatId>/plans/<planId>/start")
@require_login
async def start_research(chatId: str, planId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    chat_id, plan_id = parse_uuid(chatId, "chatId"), parse_uuid(planId, "planId")
    data = parse(ResearchStart, request.get_json(silent=True), "body")
    user_id = current_user().user_id
    runner: JobRunner = current_app.extensions["jobs_runner"]
    factory: Callable[..., ChatModel] = current_app.extensions["tutor_model_factory"]
    async with get_core_session() as session:
        await service.get_chat(session, user_id, chat_id)
        ai = await user_ai_choice(session, data.model.provider, data.model.model)
        service.check_mode("research", ai.provider)
        # Built here, in the request: CLI adapters read the user's login from it.
        steps_model = factory(ai.provider, ai.model, ai.key, web=True, research=True)
        report_model = factory(ai.provider, ai.model, ai.key, research=True)
        job, plan = await service.start_research(
            session, user_id, chat_id, plan_id, runner
        )
        shown = await service.with_attachments(session, user_id, plan)
    app = current_app._get_current_object()  # type: ignore[attr-defined]  # the job runs outside any request

    def after_write() -> None:
        with app.app_context():
            scheduler.request_sync(user_id)

    handler = research.make_handler(
        research.Job(
            current_app.extensions["core_sessionmaker"],
            user_id,
            chat_id,
            plan,
            steps_model,
            report_model,
            current_app.extensions["data_dir"],
            after_write,
            current_app.extensions["knowledge_store"],
        )
    )
    runner.submit(handler, job.id, job.machine_id)
    body = ResearchStarted(job_id=job.id, plan=ResearchPlan.model_validate(shown))
    return Response(
        body.model_dump_json(by_alias=True), mimetype="application/json"
    ), 202


@blueprint.post("/chats/<chatId>/plans/<planId>/cancel")
@require_login
async def cancel_research(chatId: str, planId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    chat_id, plan_id = parse_uuid(chatId, "chatId"), parse_uuid(planId, "planId")
    async with get_core_session() as session:
        plan = await service.cancel_research(
            session,
            current_user().user_id,
            chat_id,
            plan_id,
            current_app.extensions["jobs_runner"],
        )
        plan = await service.with_attachments(session, current_user().user_id, plan)
    return _plan(plan)


@blueprint.get("/chats/<chatId>/plans/<planId>/stream")
@require_login
async def stream_research(chatId: str, planId: str) -> Response:  # noqa: N803  # matches the contract
    chat_id, plan_id = parse_uuid(chatId, "chatId"), parse_uuid(planId, "planId")
    user_id = current_user().user_id
    runner: JobRunner = current_app.extensions["jobs_runner"]
    async with get_core_session() as session:
        plan = await service.get_plan(session, user_id, chat_id, plan_id, runner)
    if not plan.get("jobId"):
        raise ConflictError("research_not_started", "The research has not started")
    events = _research_events(user_id, uuid.UUID(plan["jobId"]), runner)
    return Response(
        stream_with_context(events),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _poll(
    user_id: uuid.UUID, job_id: uuid.UUID, runner: JobRunner, after: int
) -> tuple[Job | None, bool, list[JobLog]]:
    """The job, whether its handler lives, and the log lines after `after`."""
    async with get_core_session() as session:
        job = await jobs.get_job(session, user_id, job_id)  # before the logs
        live = runner.is_active(job_id)
        logs = await jobs.logs_after(session, job_id, after)
    return job, live, logs


def _research_events(
    user_id: uuid.UUID, job_id: uuid.UUID, runner: JobRunner
) -> Iterator[str]:
    """Replays the stored events, then follows them live until `done`."""
    last = -1
    while True:
        job, live, logs = asyncio.run(_poll(user_id, job_id, runner, last))
        for line in logs:
            last = line.seq
            try:
                event = json.loads(line.line)
                kind = str(event.pop("type"))
            except (ValueError, KeyError, AttributeError):
                continue
            yield _event(kind, event)
            if kind == "done":
                return
        if not live:  # the handler is gone without a `done`: cancel, crash, restart
            code = "research_interrupted"
            if job is not None and job.status == "cancelled":
                code = "research_cancelled"
            elif job is not None and job.status == "failed":
                code = job.error_code or "research_failed"
            yield _event("research_error", {"code": code})
            yield _event("done", {})
            return
        sleep(POLL_SECONDS)


def _event(kind: str, data: dict[str, Any]) -> str:
    return f"event: {kind}\ndata: {json.dumps(data)}\n\n"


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
