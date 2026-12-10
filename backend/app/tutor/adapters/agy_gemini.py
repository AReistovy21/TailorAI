"""Gemini through the user's own `agy` CLI behind the ChatModel port.

Same text protocol for tools as the Claude Code adapter (a `TOOL_CALL {...}` line).
"""

import json
import tempfile
from collections.abc import AsyncIterator
from contextlib import ExitStack, aclosing
from pathlib import Path
from typing import Any

from app.core import agy_cli, agy_web, claude_cli
from app.tutor.adapters.claude_code import TOOL_RULES, _LineGate, parse_call, render
from app.tutor.model import TextDelta, ToolCall, Usage, WebActivity, check_model_id

# The prompt travels in argv (`-p=...`); Windows allows about 32k characters.
MAX_PROMPT_CHARS = 24_000
CUT_MARK = "\n[...cut...]"


class PromptTooLongError(Exception):
    """Even the system text and the last turn do not fit in argv."""

    code = "prompt_too_long"


def fit_prompt(
    system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
) -> str:
    """The prompt under the cap: oldest turns go first, then the last text is cut."""
    msgs = list(messages)
    while True:
        prompt = system + "\n\n" + render(msgs, tools)
        if len(prompt) <= MAX_PROMPT_CHARS:
            return prompt
        if len(msgs) > 1:
            msgs.pop(0)
            continue
        over = len(prompt) - MAX_PROMPT_CHARS + len(CUT_MARK)
        content = msgs[0].get("content") if msgs else None
        if not isinstance(content, str) or over >= len(content):
            raise PromptTooLongError("The conversation is too long for the model")
        msgs = [{**msgs[0], "content": content[:-over] + CUT_MARK}]


def _event(line: str) -> dict[str, Any]:
    try:
        event = json.loads(line)
    except ValueError:
        return {}
    return event if isinstance(event, dict) else {}


def _delta(event: dict[str, Any]) -> str | None:
    step = event.get("step_update") or {}
    if (
        event.get("event") == "step_update"
        and step.get("step_type") == "agent_response"
    ):
        return step.get("text_delta") or None
    return None


def _usage(event: dict[str, Any]) -> Usage | None:
    if event.get("event") != "result":
        return None
    used = (event.get("result") or {}).get("usage")
    if not isinstance(used, dict):
        return None
    return Usage(int(used.get("input_tokens", 0)), int(used.get("output_tokens", 0)))


_DETAIL_KEYS = ("query", "Query", "url", "Url", "URL", "q")


def _find_detail(node: object, depth: int = 0) -> str:
    """The first query or URL string in a step's parameters (their shape is agy's)."""
    if isinstance(node, str) and depth > 0:
        try:  # parameters may arrive as a JSON string
            return _find_detail(json.loads(node), depth + 1) if depth < 3 else ""
        except ValueError:
            return ""
    if isinstance(node, dict) and depth < 4:
        for key in _DETAIL_KEYS:
            if isinstance(node.get(key), str):
                return str(node[key])
        for value in node.values():
            if found := _find_detail(value, depth + 1):
                return found
    return ""


def web_activity(event: dict[str, Any], seen: set[str]) -> WebActivity | None:
    """A search_web or read_url step going ACTIVE, once per step."""
    step = event.get("step_update") or {}
    if event.get("event") != "step_update" or step.get("state") != "ACTIVE":
        return None
    name = step.get("tool_name")
    if name not in agy_web.ALLOWED_STEPS:
        return None
    detail = _find_detail({k: v for k, v in step.items() if k != "tool_name"})[:500]
    key = str(step.get("step_id") or step.get("id") or f"{name}:{detail}")
    if key in seen:
        return None
    seen.add(key)
    return WebActivity("search" if name == "search_web" else "open", detail)


class AgyGeminiModel:
    def __init__(
        self,
        model: str,
        effort: str | None = None,
        home: Path | None = None,
        web: bool = False,
        timeout_s: float | None = None,
    ) -> None:
        self._model, self._effort = check_model_id(model), effort
        self._home, self._web = home, web
        self._timeout = timeout_s or claude_cli.TIMEOUT_S

    async def stream(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[TextDelta | ToolCall | Usage | WebActivity]:
        if tools:
            system += "\n\n" + TOOL_RULES + json.dumps(tools)
        prompt = fit_prompt(system, messages, tools)
        gate = _LineGate()
        monitor = agy_web.AgyMonitor()
        used: Usage | None = None
        seen: set[str] = set()
        with (
            tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as empty,
            ExitStack() as stack,
        ):
            # Web mode: agy's own search and read_url only, everything else denied.
            web_args = (
                [f"--settings={stack.enter_context(agy_web.settings_file())}"]
                if self._web
                else []
            )
            args = [
                *agy_cli.BASE_ARGS,
                *web_args,
                f"--model={self._model}",
                *([f"--effort={self._effort}"] if self._effort else []),
                f"-p={prompt}",
            ]
            run = claude_cli.run(
                args, "", Path(empty), agy_cli.command(), self._home, self._timeout
            )
            # aclosing: an early raise must kill the process at once.
            async with aclosing(run) as lines:
                async for line in lines:
                    event = _event(line)
                    if self._web:
                        monitor.check(event)
                        if activity := web_activity(event, seen):
                            yield activity
                    used = _usage(event) or used
                    piece = _delta(event)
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
