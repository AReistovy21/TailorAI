"""One tutor turn: call the model, run its tools, repeat, then save."""

import logging
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from app.db.core import get_core_session
from app.tutor import service
from app.tutor.model import ChatModel, TextDelta, ToolCall
from app.tutor.tools import TOOLS, run_tool

MAX_MODEL_CALLS = 8
PROMPTS = Path(__file__).parent / "prompts"
log = logging.getLogger(__name__)

type Event = tuple[str, dict[str, Any]]


def load_system_prompt() -> str:
    """Numbered fragments (two leading digits) in name order."""
    files = sorted(p for p in PROMPTS.glob("*.md") if p.name[:2].isdigit())
    return "\n\n---\n\n".join(p.read_text(encoding="utf-8").strip() for p in files)


async def run_turn(
    model: ChatModel,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    messages: list[dict[str, Any]],
) -> AsyncIterator[Event]:
    """Events of the turn; the new messages are saved only when it succeeds."""
    system = load_system_prompt()
    new: list[service.NewMessage] = []
    cited: dict[uuid.UUID, str] = {}
    try:
        for _ in range(MAX_MODEL_CALLS):
            text, calls = "", []
            async for piece in model.stream(system, list(messages), TOOLS):
                if isinstance(piece, TextDelta):
                    text += piece.text
                    yield "text", {"delta": piece.text}
                else:
                    calls.append(piece)
            tool_calls = [{"id": c.id, "name": c.name, "args": c.args} for c in calls]
            messages.append(
                {"role": "assistant", "content": text, "toolCalls": tool_calls}
            )
            if not calls:
                data: dict[str, Any] = {
                    "citations": [
                        {"noteId": str(i), "title": t} for i, t in cited.items()
                    ]
                }
                new.append(("assistant", text, data))
                async with get_core_session() as session:
                    saved = await service.add_messages(session, user_id, chat_id, new)
                yield "done", {"messageId": str(saved[-1].id)}
                return
            new.append(("assistant", text, {"toolCalls": tool_calls}))
            async for event in _run_tools(user_id, calls, messages, new, cited):
                yield event
        yield (
            "error",
            {"code": "too_many_steps", "message": "The tutor needed too many steps"},
        )
    except Exception as error:  # noqa: BLE001 - the stream must end with an error event
        log.warning(
            "tutor turn failed: %s", type(error).__name__
        )  # never the message: may hold a key
        yield "error", {"code": "model_failed", "message": "The model could not answer"}


async def _run_tools(
    user_id: uuid.UUID,
    calls: list[ToolCall],
    messages: list[dict[str, Any]],
    new: list[service.NewMessage],
    cited: dict[uuid.UUID, str],
) -> AsyncIterator[Event]:
    for call in calls:
        yield "tool", {"name": call.name, "args": call.args}
        async with get_core_session() as session:
            result, notes = await run_tool(session, user_id, call)
        for note_id, title in notes:
            if note_id not in cited:
                cited[note_id] = title
                yield "citation", {"noteId": str(note_id), "title": title}
        messages.append({"role": "tool", "toolCallId": call.id, "content": result})
        new.append(("tool", result, {"toolCallId": call.id}))
