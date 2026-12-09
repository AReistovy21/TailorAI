"""Amazon Bedrock (Converse API) behind the ChatModel port."""

import asyncio
import json
from collections.abc import AsyncIterator, Iterator
from typing import Any

from app.tutor.model import TextDelta, ToolCall, Usage

MAX_TOKENS = 4096
# Only the Qwen models: the cost the owner accepted; add a prefix to allow more.
ALLOWED_PREFIXES = ("qwen.",)


def to_converse(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in messages:
        if m["role"] == "tool":
            block = {
                "toolResult": {
                    "toolUseId": m["toolCallId"],
                    "content": [{"text": m["content"] or " "}],
                }
            }
            if (
                out
                and out[-1]["role"] == "user"
                and "toolResult" in out[-1]["content"][0]
            ):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        elif m["role"] == "assistant" and m.get("toolCalls"):
            blocks: list[dict[str, Any]] = []
            if m["content"]:
                blocks.append({"text": m["content"]})
            blocks += [
                {
                    "toolUse": {
                        "toolUseId": c["id"],
                        "name": c["name"],
                        "input": c["args"],
                    }
                }
                for c in m["toolCalls"]
            ]
            out.append({"role": "assistant", "content": blocks})
        else:
            out.append({"role": m["role"], "content": [{"text": m["content"] or " "}]})
    return out


def parse_events(
    events: Iterator[dict[str, Any]],
) -> Iterator[TextDelta | ToolCall | Usage]:
    """Converse stream events to the port's items; a tool call is whole at its stop."""
    tools: dict[int, dict[str, Any]] = {}
    for ev in events:
        if "contentBlockStart" in ev:
            start = ev["contentBlockStart"]
            use = start.get("start", {}).get("toolUse")
            if use:
                tools[start["contentBlockIndex"]] = {
                    "id": use["toolUseId"],
                    "name": use["name"],
                    "json": "",
                }
        elif "contentBlockDelta" in ev:
            d = ev["contentBlockDelta"]
            delta = d["delta"]
            if "text" in delta:
                yield TextDelta(delta["text"])
            elif "toolUse" in delta and d["contentBlockIndex"] in tools:
                tools[d["contentBlockIndex"]]["json"] += delta["toolUse"]["input"]
        elif "contentBlockStop" in ev:
            t = tools.pop(ev["contentBlockStop"]["contentBlockIndex"], None)
            if t:
                try:
                    args = json.loads(t["json"] or "{}")
                except ValueError:
                    args = {}
                yield ToolCall(
                    t["id"], t["name"], args if isinstance(args, dict) else {}
                )
        elif "metadata" in ev:
            u = ev["metadata"].get("usage", {})
            yield Usage(u.get("inputTokens", 0), u.get("outputTokens", 0))


class BedrockModel:
    def __init__(self, model: str, region: str) -> None:
        if not model.startswith(ALLOWED_PREFIXES):
            raise ValueError("model not allowed on Bedrock")
        self._model, self._region = model, region

    def _events(self, kwargs: dict[str, Any]) -> Iterator[dict[str, Any]]:
        import boto3  # prod extra

        client = boto3.client("bedrock-runtime", region_name=self._region)
        yield from client.converse_stream(**kwargs)["stream"]

    async def stream(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[TextDelta | ToolCall | Usage]:
        kwargs: dict[str, Any] = {
            "modelId": self._model,
            "system": [{"text": system}],
            "messages": to_converse(messages),
            "inferenceConfig": {"maxTokens": MAX_TOKENS},
        }
        if tools:
            kwargs["toolConfig"] = {
                "tools": [
                    {
                        "toolSpec": {
                            "name": t["name"],
                            "description": t["description"],
                            "inputSchema": {"json": t["parameters"]},
                        }
                    }
                    for t in tools
                ]
            }
        queue: asyncio.Queue[TextDelta | ToolCall | Usage | BaseException | None] = (
            asyncio.Queue()
        )
        loop = asyncio.get_running_loop()

        def pump() -> None:
            try:
                for item in parse_events(self._events(kwargs)):
                    loop.call_soon_threadsafe(queue.put_nowait, item)
                loop.call_soon_threadsafe(queue.put_nowait, None)
            except BaseException as error:  # noqa: BLE001  # handed to the caller below
                loop.call_soon_threadsafe(queue.put_nowait, error)

        task = asyncio.create_task(asyncio.to_thread(pump))
        try:
            while (item := await queue.get()) is not None:
                if isinstance(item, BaseException):
                    raise item
                yield item
        finally:
            await task
