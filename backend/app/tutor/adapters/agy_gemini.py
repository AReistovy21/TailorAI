"""Gemini through the user's own `agy` CLI behind the ChatModel port.

Same text protocol for tools as the Claude Code adapter (a `TOOL_CALL {...}` line).
"""

import json
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from app.core import agy_cli, claude_cli
from app.tutor.adapters.claude_code import TOOL_RULES, _LineGate, parse_call, render
from app.tutor.model import TextDelta, ToolCall, Usage, check_model_id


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


class AgyGeminiModel:
    def __init__(self, model: str, effort: str | None = None) -> None:
        self._model, self._effort = check_model_id(model), effort

    async def stream(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[TextDelta | ToolCall | Usage]:
        if tools:
            system += "\n\n" + TOOL_RULES + json.dumps(tools)
        prompt = system + "\n\n" + render(messages, tools)
        gate = _LineGate()
        used: Usage | None = None
        with tempfile.TemporaryDirectory() as empty:
            args = [
                *agy_cli.BASE_ARGS,
                f"--model={self._model}",
                *([f"--effort={self._effort}"] if self._effort else []),
                f"-p={prompt}",
            ]
            async for line in claude_cli.run(args, "", Path(empty), agy_cli.command()):
                event = _event(line)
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
