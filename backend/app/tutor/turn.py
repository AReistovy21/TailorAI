"""One tutor turn: call the model, run its tools, repeat, then save."""

import logging
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from flask import current_app

from app.core.agy_web import AgyToolBlockedError
from app.db.core import get_core_session
from app.tutor import service
from app.tutor.adapters.agy_gemini import PromptTooLongError
from app.tutor.model import ChatModel, TextDelta, ToolCall, Usage, WebActivity
from app.tutor.schemas import ChatMode
from app.tutor.tools import (
    ASK,
    PLAN,
    TOOLS,
    Cited,
    parse_plan,
    parse_question,
    run_tool,
)

MAX_MODEL_CALLS = 8
MAX_FOLLOWUP_CALLS = 10
NO_REPORT = (
    "Il report non e' piu' disponibile (file cancellato o illeggibile): rispondi "
    "senza, e nella PRIMA riga dillo all'utente."
)
PROMPTS = Path(__file__).parent / "prompts"
log = logging.getLogger(__name__)

type Event = tuple[str, dict[str, Any]]


def load_system_prompt(mode: ChatMode = "tutor", followup: bool = False) -> str:
    """The numbered fragments of `base/`, then `<mode>/` (`followup/` with a report)."""
    files = [
        p
        for folder in ("base", "followup" if followup else mode)
        for p in sorted((PROMPTS / folder).glob("*.md"))
        if p.name[:2].isdigit()
    ]
    return "\n\n---\n\n".join(p.read_text(encoding="utf-8").strip() for p in files)


def tools_for(mode: ChatMode) -> list[dict[str, Any]]:
    """ask_question (the quiz card) is tutor only; propose_plan is research only."""
    if mode == "research":
        return [t for t in TOOLS if t["name"] == PLAN]
    hidden = {PLAN} if mode == "tutor" else {PLAN, ASK}
    return [t for t in TOOLS if t["name"] not in hidden]


def unknown_in(call: ToolCall, mode: ChatMode) -> bool:
    return call.name not in {t["name"] for t in tools_for(mode)}


async def run_turn(
    model: ChatModel,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    messages: list[dict[str, Any]],
    data_dir: Path,
    mode: ChatMode = "tutor",
    report: str | None = None,
) -> AsyncIterator[Event]:
    """Events of the turn; the new messages are saved only when it succeeds.

    `report` is set on a research follow-up: the report text, or "" if unreadable.
    """
    follow = report is not None
    system = load_system_prompt(mode, follow)
    if report:
        system += f"\n\n<report>\n{report}\n</report>"
    elif follow:
        system += "\n\n" + NO_REPORT
    tools = tools_for(mode)
    new: list[service.NewMessage] = []
    cited: dict[uuid.UUID, tuple[str, str]] = {}  # file id -> title, path
    used = [0, 0]  # models that report no usage count as 0
    try:
        for _ in range(MAX_FOLLOWUP_CALLS if follow else MAX_MODEL_CALLS):
            text, calls = "", []
            async for piece in model.stream(system, list(messages), tools):
                if isinstance(piece, TextDelta):
                    text += piece.text
                    yield "text", {"delta": piece.text}
                elif isinstance(piece, Usage):
                    used[0] += piece.input_tokens
                    used[1] += piece.output_tokens
                elif isinstance(piece, WebActivity):
                    continue  # only a research job shows it
                else:
                    calls.append(piece)
            tool_calls = [{"id": c.id, "name": c.name, "args": c.args} for c in calls]
            messages.append(
                {"role": "assistant", "content": text, "toolCalls": tool_calls}
            )
            asked = next(
                (
                    (c, q)
                    for c in calls
                    if mode == "tutor"
                    and c.name == ASK
                    and (q := parse_question(c.args))
                ),
                None,
            )
            if asked:  # the student answers next: the turn ends, no more model calls
                others = [c for c in calls if c.name != ASK]
                data: dict[str, Any] = {"citations": _citations(cited)}
                question_id = str(uuid.uuid4())
                prompt, options = asked[1]
                data["question"] = {
                    "id": question_id,
                    "prompt": prompt,
                    "options": options,
                    "answer": None,
                }
                if others:
                    other_calls = [t for t in tool_calls if t["name"] != ASK]
                    new.append(("assistant", "", {"toolCalls": other_calls}))
                    async for event in _run_tools(
                        user_id, data_dir, others, messages, new, cited, mode
                    ):
                        yield event
                    data["citations"] = _citations(cited)
                new.append(("assistant", text, data))
                async with get_core_session() as session:
                    saved = await service.add_messages(session, user_id, chat_id, new)
                yield (
                    "question",
                    {
                        "questionId": question_id,
                        "prompt": prompt,
                        "options": options,
                    },
                )
                yield "usage", {"inputTokens": used[0], "outputTokens": used[1]}
                yield "done", {"messageId": str(saved[-1].id)}
                return
            planned = next(
                (
                    p
                    for c in calls
                    if mode == "research"
                    and c.name == PLAN
                    and (p := parse_plan(c.args))
                ),
                None,
            )
            if planned:  # the user edits and approves next: the turn ends
                title, goal, questions = planned
                plan = {
                    "planId": str(uuid.uuid4()),
                    "title": title,
                    "goal": goal,
                    "steps": [
                        {"id": str(i), "question": q} for i, q in enumerate(questions)
                    ],
                    "status": "draft",
                }
                new.append(("assistant", text, {"plan": plan}))
                async with get_core_session() as session:
                    saved = await service.add_messages(session, user_id, chat_id, new)
                yield "plan", plan
                yield "usage", {"inputTokens": used[0], "outputTokens": used[1]}
                yield "done", {"messageId": str(saved[-1].id)}
                return
            if not calls:
                data = {"citations": _citations(cited)}
                if follow:
                    data["followUp"] = True
                new.append(("assistant", text, data))
                async with get_core_session() as session:
                    saved = await service.add_messages(session, user_id, chat_id, new)
                yield "usage", {"inputTokens": used[0], "outputTokens": used[1]}
                yield "done", {"messageId": str(saved[-1].id)}
                return
            new.append(("assistant", text, {"toolCalls": tool_calls}))
            async for event in _run_tools(
                user_id, data_dir, calls, messages, new, cited, mode
            ):
                yield event
        yield (
            "error",
            {"code": "too_many_steps", "message": "The tutor needed too many steps"},
        )
    except (PromptTooLongError, AgyToolBlockedError) as error:
        if isinstance(error, AgyToolBlockedError):
            log.warning("agy blocked: %s", error)  # step names only
        yield "error", {"code": error.code, "message": str(error)}
    except Exception as error:  # noqa: BLE001 - the stream must end with an error event
        log.warning(
            "tutor turn failed: %s", type(error).__name__
        )  # never the message: may hold a key
        yield "error", {"code": "model_failed", "message": "The model could not answer"}


def _citations(cited: dict[uuid.UUID, tuple[str, str]]) -> list[dict[str, str]]:
    return [{"noteId": str(i), "title": t, "path": p} for i, (t, p) in cited.items()]


async def _run_tools(
    user_id: uuid.UUID,
    data_dir: Path,
    calls: list[ToolCall],
    messages: list[dict[str, Any]],
    new: list[service.NewMessage],
    cited: dict[uuid.UUID, tuple[str, str]],
    mode: ChatMode,
) -> AsyncIterator[Event]:
    for call in calls:
        yield "tool", {"name": call.name, "args": call.args}
        result: str
        exposed: Cited
        if unknown_in(call, mode):
            result, exposed = "unknown tool", []
        else:
            async with get_core_session() as session:
                result, exposed = await run_tool(
                    session,
                    user_id,
                    data_dir,
                    call,
                    current_app.extensions["knowledge_store"],
                )
        for note_id, title, path in exposed:
            if note_id not in cited:
                cited[note_id] = (title, path)
                yield "citation", {"noteId": str(note_id), "title": title, "path": path}
        messages.append({"role": "tool", "toolCallId": call.id, "content": result})
        new.append(("tool", result, {"toolCallId": call.id}))
