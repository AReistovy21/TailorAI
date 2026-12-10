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
from app.tutor.model import TextDelta, ToolCall, Usage, WebActivity, check_model_id

MARK = "TOOL_CALL"
WEB_TOOLS = "WebSearch,WebFetch"
TOOL_RULES = (
    "You have these tools, and you must use them instead of saying you cannot. "
    "You may write normal text first; to use a tool, put as the LAST line of your "
    f'answer exactly `{MARK} {{"name": "<tool>", "args": {{...}}}}` '
    "and nothing after it. "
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


def web_activity(line: str, seen: set[str]) -> list[WebActivity]:
    """The WebSearch and WebFetch calls of one `assistant` event (each id once)."""
    if '"tool_use"' not in line:
        return []
    try:
        event = json.loads(line)
    except ValueError:
        return []
    blocks = (
        (event.get("message") or {}).get("content")
        if event.get("type") == "assistant"
        else None
    )
    out: list[WebActivity] = []
    for block in blocks if isinstance(blocks, list) else []:
        if not isinstance(block, dict) or block.get("type") != "tool_use":
            continue
        args: dict[str, Any] = block.get("input") or {}
        if not isinstance(args, dict):
            continue
        key = str(block.get("id", ""))
        if key in seen:
            continue
        seen.add(key)
        if block.get("name") == "WebSearch" and isinstance(args.get("query"), str):
            out.append(WebActivity("search", args["query"][:500]))
        elif block.get("name") == "WebFetch" and isinstance(args.get("url"), str):
            out.append(WebActivity("open", args["url"][:500]))
    return out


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


class _LineGate:
    """Streams text, but a line that starts with MARK is held back as a tool call."""

    def __init__(self) -> None:
        self.head: str | None = ""  # the start of the current line, while undecided
        self.call: str | None = None

    def feed(self, piece: str) -> str:
        out: list[str] = []
        for i, ch in enumerate(piece):
            if self.call is not None:
                self.call += piece[i:]
                break
            if self.head is None:
                out.append(ch)
                self.head = "" if ch == "\n" else None
                continue
            self.head += ch
            if self.head.startswith(MARK):
                self.call, self.head = self.head, None
            elif not MARK.startswith(self.head):
                out.append(self.head)
                self.head = "" if self.head.endswith("\n") else None
        return "".join(out)


def _tool_args(web: bool) -> list[str]:
    """No CLI tool at all, or (explain mode) only web search and fetch."""
    if not web:
        return ["--tools", ""]
    return ["--tools", WEB_TOOLS, "--allowedTools", WEB_TOOLS]


class ClaudeCodeModel:
    def __init__(
        self,
        model: str,
        command: Sequence[str] | None = None,
        effort: str | None = None,
        home: Path | None = None,
        web: bool = False,
        timeout_s: float | None = None,
    ) -> None:
        self._model, self._command = check_model_id(model), command
        self._effort, self._home, self._web = effort, home, web
        self._timeout = timeout_s or claude_cli.TIMEOUT_S

    async def stream(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[TextDelta | ToolCall | Usage | WebActivity]:
        if tools:
            system += "\n\n" + TOOL_RULES + json.dumps(tools)
        gate = _LineGate()
        used: Usage | None = None
        seen: set[str] = set()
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
                *_tool_args(self._web),
                f"--model={self._model}",
                *([f"--effort={self._effort}"] if self._effort else []),
                "--system-prompt-file",
                str(prompt_file),
            ]
            async for line in claude_cli.run(
                args,
                render(messages, tools),
                Path(empty),
                self._command,
                self._home,
                self._timeout,
            ):
                used = _usage(line) or used
                if self._web:
                    for activity in web_activity(line, seen):
                        yield activity
                piece = _delta(line)
                if not piece:
                    continue
                text = gate.feed(piece) if tools else piece
                if text:
                    yield TextDelta(text)
        if gate.call is not None:
            yield parse_call(gate.call, tools) or TextDelta(gate.call)
        elif gate.head:
            yield TextDelta(gate.head)
        if used:
            yield used
