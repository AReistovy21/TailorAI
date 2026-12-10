"""Anthropic Messages API behind the ChatModel port."""

from collections.abc import AsyncIterator
from typing import Any

from app.tutor.model import TextDelta, ToolCall, Usage, WebActivity

MAX_TOKENS = 4096
LONG_MAX_TOKENS = 16000  # a research report
MAX_RESUMES = 3
# Basic version: the newer ones run searches inside code execution (dynamic filtering).
WEB_TOOL = {"type": "web_search_20250305", "name": "web_search", "max_uses": 5}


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
    def __init__(
        self, model: str, api_key: str, web: bool = False, long_answer: bool = False
    ) -> None:
        self._model, self._key, self._web = model, api_key, web
        self._max_tokens = LONG_MAX_TOKENS if long_answer else MAX_TOKENS

    async def stream(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[TextDelta | ToolCall | Usage | WebActivity]:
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
        if self._web:  # runs on Anthropic's side: no fetch from this server
            declared.append(WEB_TOOL)
        history: Any = to_anthropic(messages)
        sources: dict[str, str] = {}  # url -> title, from the web citations
        streamed = ""
        tokens = [0, 0]
        for _ in range(MAX_RESUMES + 1):
            async with client.messages.stream(
                model=self._model,
                max_tokens=self._max_tokens,
                system=system,
                messages=history,
                tools=declared,
            ) as stream:
                async for text in stream.text_stream:
                    streamed += text
                    yield TextDelta(text)
                final = await stream.get_final_message()
            tokens[0] += final.usage.input_tokens
            tokens[1] += final.usage.output_tokens
            for block in final.content:
                if self._web:
                    for activity in web_activity(block):
                        yield activity
                for cite in getattr(block, "citations", None) or []:
                    url = getattr(cite, "url", None)
                    if isinstance(url, str) and url.startswith(("https://", "http://")):
                        sources[url] = getattr(cite, "title", None) or url
                if block.type == "tool_use":
                    args = block.input if isinstance(block.input, dict) else {}
                    yield ToolCall(block.id, block.name, args)
            if final.stop_reason != "pause_turn":
                break
            # a long server-side search paused: send the turn back unchanged to go on
            history = [
                *history,
                {
                    "role": "assistant",
                    "content": [b.model_dump(exclude_none=True) for b in final.content],
                },
            ]
        new = [(u, t) for u, t in sources.items() if u not in streamed]
        if new:
            yield TextDelta(
                "\n\n**Fonti web**\n" + "\n".join(_link(u, t) for u, t in new)
            )
        yield Usage(tokens[0], tokens[1])


def web_activity(block: Any) -> list[WebActivity]:
    """A server-side search (its query) or its result pages, from a finished block."""
    if block.type == "server_tool_use" and getattr(block, "name", "") == "web_search":
        query = (getattr(block, "input", None) or {}).get("query")
        return [WebActivity("search", query[:500])] if isinstance(query, str) else []
    if block.type == "web_search_tool_result":
        found = block.content if isinstance(block.content, list) else []
        return [
            WebActivity("open", r.url[:500], getattr(r, "title", None))
            for r in found
            if isinstance(getattr(r, "url", None), str)
        ]
    return []


def _link(url: str, title: str) -> str:
    """A Markdown list item; brackets in a page title cannot break the link."""
    clean = title.replace("[", "(").replace("]", ")").replace("\n", " ")
    return f"- [{clean}]({url.replace(')', '%29').replace(' ', '%20')})"
