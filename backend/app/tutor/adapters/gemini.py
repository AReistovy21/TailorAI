"""Google Gemini (google-genai) behind the ChatModel port."""

from collections.abc import AsyncIterator
from typing import Any

from app.tutor.adapters.anthropic import _link
from app.tutor.model import TextDelta, ToolCall, Usage, WebActivity

NO_NOTES = (
    "\n\nIn questa risposta NON hai accesso agli appunti dello studente "
    "(nessuno strumento search_notes o read_note): usa la ricerca web e la tua "
    "conoscenza, e dì che gli appunti non sono stati consultati."
)


def to_gemini(messages: list[dict[str, Any]]) -> list[Any]:
    from google.genai import types

    names = {c["id"]: c["name"] for m in messages for c in m.get("toolCalls") or []}
    out: list[Any] = []
    for m in messages:
        if m["role"] == "tool":
            part = types.Part.from_function_response(
                name=names.get(m["toolCallId"], "tool"),
                response={"result": m["content"]},
            )
            out.append(types.Content(role="user", parts=[part]))
        elif m["role"] == "assistant":
            parts = [types.Part(text=m["content"])] if m["content"] else []
            parts += [
                types.Part(
                    function_call=types.FunctionCall(
                        id=c["id"], name=c["name"], args=c["args"]
                    )
                )
                for c in m.get("toolCalls") or []
            ]
            out.append(types.Content(role="model", parts=parts))
        else:
            out.append(
                types.Content(role="user", parts=[types.Part(text=m["content"])])
            )
    return out


class GeminiModel:
    def __init__(self, model: str, api_key: str, web: bool = False) -> None:
        self._model, self._key, self._web = model, api_key, web

    async def stream(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[TextDelta | ToolCall | Usage | WebActivity]:
        from google import genai
        from google.genai import types

        declarations = [
            types.FunctionDeclaration(
                name=t["name"],
                description=t["description"],
                parameters_json_schema=t["parameters"],
            )
            for t in tools
        ]
        if self._web:
            # Search grounding and function calls only combine in the preview
            # Interactions API; here the grounded answer cannot read the notes.
            system += NO_NOTES
        config = types.GenerateContentConfig(
            system_instruction=system,
            tools=[
                types.Tool(google_search=types.GoogleSearch())
                if self._web
                else types.Tool(function_declarations=declarations)
            ],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            ),
        )
        client = genai.Client(api_key=self._key)
        stream = await client.aio.models.generate_content_stream(
            model=self._model, contents=to_gemini(messages), config=config
        )
        n = 0
        usage = None
        sources: dict[str, str] = {}
        queries: list[str] = []
        streamed = ""
        async for chunk in stream:
            usage = chunk.usage_metadata or usage  # the last chunk holds the totals
            if chunk.candidates and chunk.candidates[0].grounding_metadata:
                meta = chunk.candidates[0].grounding_metadata
                queries += [
                    q for q in meta.web_search_queries or [] if q not in queries
                ]
                for g in meta.grounding_chunks or []:
                    uri = g.web.uri if g.web else None
                    if uri and uri.startswith(("https://", "http://")):
                        sources[uri] = (g.web.title if g.web else None) or uri
            for part in (
                (chunk.candidates[0].content.parts or [])
                if chunk.candidates and chunk.candidates[0].content
                else []
            ):
                if part.text:
                    streamed += part.text
                    yield TextDelta(part.text)
                if part.function_call and part.function_call.name:
                    n += 1
                    call = part.function_call
                    yield ToolCall(
                        call.id or f"gemini-{n}", call.name or "", dict(call.args or {})
                    )
        if self._web:  # grounding arrives with the chunks: shown at the end
            for query in queries:
                yield WebActivity("search", query[:500])
            for uri, title in sources.items():
                yield WebActivity("open", uri[:500], title)
        new = [(u, t) for u, t in sources.items() if u not in streamed]
        if new:
            yield TextDelta(
                "\n\n**Fonti web**\n" + "\n".join(_link(u, t) for u, t in new)
            )
        if usage:
            yield Usage(
                usage.prompt_token_count or 0, usage.candidates_token_count or 0
            )
