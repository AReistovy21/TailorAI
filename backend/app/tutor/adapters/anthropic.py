"""Anthropic Messages API behind the ChatModel port."""

from collections.abc import AsyncIterator
from typing import Any

from app.tutor.model import TextDelta, ToolCall, Usage

MAX_TOKENS = 4096


def to_anthropic(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in messages:
        if m["role"] == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": m["toolCallId"],
                "content": m["content"],
            }
            if (
                out
                and out[-1]["role"] == "user"
                and isinstance(out[-1]["content"], list)
            ):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        elif m["role"] == "assistant" and m.get("toolCalls"):
            blocks: list[dict[str, Any]] = []
            if m["content"]:
                blocks.append({"type": "text", "text": m["content"]})
            blocks += [
                {
                    "type": "tool_use",
                    "id": c["id"],
                    "name": c["name"],
                    "input": c["args"],
                }
                for c in m["toolCalls"]
            ]
            out.append({"role": "assistant", "content": blocks})
        else:
            out.append({"role": m["role"], "content": m["content"]})
    return out


class AnthropicModel:
    def __init__(self, model: str, api_key: str) -> None:
        self._model, self._key = model, api_key

    async def stream(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[TextDelta | ToolCall | Usage]:
        from anthropic import AsyncAnthropic

        client = AsyncAnthropic(api_key=self._key)
        declared: Any = [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": t["parameters"],
            }
            for t in tools
        ]
        async with client.messages.stream(
            model=self._model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=to_anthropic(messages),  # type: ignore[arg-type]  # plain dicts match the SDK's TypedDicts
            tools=declared,
        ) as stream:
            async for text in stream.text_stream:
                yield TextDelta(text)
            final = await stream.get_final_message()
        for block in final.content:
            if block.type == "tool_use":
                args = block.input if isinstance(block.input, dict) else {}
                yield ToolCall(block.id, block.name, args)
        yield Usage(final.usage.input_tokens, final.usage.output_tokens)
