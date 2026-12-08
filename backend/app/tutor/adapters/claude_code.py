"""The user's own Claude Code CLI behind the ChatModel port.

The CLI's tools are off, so tool calls travel as text: the model answers with one
line `TOOL_CALL {"name":..., "args":{...}}` and the adapter turns it into a ToolCall.
"""

import json
import tempfile
import uuid
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Any

from app.core import claude_cli
from app.tutor.model import TextDelta, ToolCall, Usage

MARK = "TOOL_CALL"
TOOL_RULES = (
    "You have these tools, and you must use them instead of saying you cannot. "
    "To use one, your whole answer must be exactly one line, "
    f'`{MARK} {{"name": "<tool>", "args": {{...}}}}`, with no other text. '
    "You then receive the result in a message and continue. "
    "When no tool is needed, answer normally.\nTools (JSON):\n"
)


def render(messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> str:
    names: dict[str, str] = {}
    parts: list[str] = []
    for m in messages:
        if m["role"] == "tool":
            name = names.get(m["toolCallId"], "tool")
            parts.append(f"[Result of {name}]\n{m['content']}")
        elif m["role"] == "assistant":
            lines = [m["content"]] if m["content"] else []
            for c in m.get("toolCalls") or []:
                names[c["id"]] = c["name"]
                call = json.dumps({"name": c["name"], "args": c["args"]})
                lines.append(f"{MARK} {call}")
            parts.append("[Assistant]\n" + "\n".join(lines))
        else:
            parts.append(f"[User]\n{m['content']}")
    return "\n\n".join(parts) + "\n\n[Assistant]\nReply to the last message."


def parse_call(text: str, tools: list[dict[str, Any]]) -> ToolCall | None:
    body = text.strip().removeprefix(MARK).strip()
    try:
        data = json.loads(body)
    except ValueError:
        return None
    if not (isinstance(data, dict) and isinstance(data.get("args"), dict)):
        return None
    if data.get("name") not in {t["name"] for t in tools}:
        return None
    return ToolCall(f"cc_{uuid.uuid4().hex[:12]}", data["name"], data["args"])


def _delta(line: str) -> str | None:
    try:
        event = json.loads(line)
    except ValueError:
        return None
    if event.get("type") == "result" and event.get("is_error"):
        raise claude_cli.ClaudeCliError("claude CLI reported an error")
    inner = event.get("event") or {}
    delta = inner.get("delta") or {}
    if event.get("type") == "stream_event" and delta.get("type") == "text_delta":
        return str(delta.get("text", ""))
    return None


def _usage(line: str) -> Usage | None:
    """The token counts of the final `result` event, when the CLI reports them."""
    if '"result"' not in line:
        return None
    try:
        event = json.loads(line)
    except ValueError:
        return None
    used = event.get("usage") if event.get("type") == "result" else None
    if not isinstance(used, dict):
        return None
    return Usage(int(used.get("input_tokens", 0)), int(used.get("output_tokens", 0)))


class ClaudeCodeModel:
    def __init__(self, model: str, command: Sequence[str] | None = None) -> None:
        self._model, self._command = model, command

    async def stream(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[TextDelta | ToolCall | Usage]:
        if tools:
            system += "\n\n" + TOOL_RULES + json.dumps(tools)
        buffer, mode = "", "undecided"  # undecided -> text | call
        used: Usage | None = None
        with (
            tempfile.TemporaryDirectory() as empty,
            tempfile.TemporaryDirectory() as aside,
        ):
            # A file, not an argument: claude.CMD on Windows cuts multi-line arguments.
            prompt_file = Path(aside) / "system.md"
            prompt_file.write_text(system, encoding="utf-8")
            args = [
                *claude_cli.BASE_ARGS,
                "--output-format",
                "stream-json",
                "--include-partial-messages",
                "--verbose",
                "--tools",
                "",
                "--model",
                self._model,
                "--system-prompt-file",
                str(prompt_file),
            ]
            async for line in claude_cli.run(
                args, render(messages, tools), Path(empty), self._command
            ):
                used = _usage(line) or used
                piece = _delta(line)
                if not piece:
                    continue
                if mode == "text":
                    yield TextDelta(piece)
                    continue
                buffer += piece
                head = buffer.lstrip()
                if mode == "undecided" and tools and MARK.startswith(head[: len(MARK)]):
                    if head.startswith(MARK):
                        mode = "call"
                    continue
                if mode == "undecided":
                    mode = "text"
                    yield TextDelta(buffer)
        if mode == "call":
            call = parse_call(buffer, tools)
            yield call or TextDelta(buffer)
        elif mode == "undecided" and buffer:
            yield TextDelta(buffer)
        if used:
            yield used
