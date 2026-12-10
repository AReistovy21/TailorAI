"""The port between the tutor loop and a language model provider."""

import re
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Literal, Protocol


@dataclass(frozen=True)
class TextDelta:
    text: str


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]


@dataclass(frozen=True)
class Usage:
    """Tokens of one model call; an adapter may yield it last, or never."""

    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class WebActivity:
    """The model searched the web (`search`) or read or found a page (`open`).

    Only adapters built with `web=True` yield it, as far as the provider shows it;
    a consumer that does not care skips it (the normal chat does).
    """

    kind: Literal["search", "open"]
    detail: str  # the query, or the URL
    title: str | None = None


class ChatModel(Protocol):
    """One model turn: text pieces and tool calls, as they arrive.

    Messages are the internal dicts: `{"role":"user","content"}`,
    `{"role":"assistant","content","toolCalls":[{"id","name","args"}]}` and
    `{"role":"tool","toolCallId","content"}`. Tools are
    `{"name","description","parameters"}` with a JSON-schema `parameters`.
    """

    def stream(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[TextDelta | ToolCall | Usage | WebActivity]: ...


# Providers whose adapter can reach the web (explain mode needs it).
WEB_PROVIDERS = frozenset({"anthropic", "gemini", "claude_code", "agy_gemini"})

# One research step may search and read for a few minutes (the default is 120 s).
RESEARCH_TIMEOUT_S = 330

_MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,99}")


def check_model_id(model: str) -> str:
    """A model id that reaches a CLI argv: never empty, never starts like a flag."""
    if not _MODEL_ID.fullmatch(model):
        raise ValueError("invalid model id")
    return model


def build_model(
    provider: str,
    model: str,
    api_key: str | None,
    effort: str | None = None,
    web: bool = False,
    research: bool = False,
) -> ChatModel:
    """The adapter of a provider; the SDK is imported only when it streams.

    `effort` (low|medium|high) is used by the CLI adapters only; the API adapters
    ignore it (no thinking level is sent to the Anthropic or Gemini API).
    `web` turns on the provider's web tool (explain mode); see WEB_PROVIDERS.
    `research` allows the long calls of a research job (longer CLI timeout, bigger
    answers) and changes nothing else.
    """
    cli_timeout = RESEARCH_TIMEOUT_S if research else None
    if provider == "claude_code":
        from app.core.cli_accounts import request_home
        from app.tutor.adapters.claude_code import ClaudeCodeModel

        return ClaudeCodeModel(
            model,
            effort=effort,
            home=request_home(provider),
            web=web,
            timeout_s=cli_timeout,
        )
    if provider == "agy_gemini":
        from app.core.cli_accounts import request_home
        from app.tutor.adapters.agy_gemini import AgyGeminiModel

        return AgyGeminiModel(
            model,
            effort=effort,
            home=request_home(provider),
            web=web,
            timeout_s=cli_timeout,
        )
    if provider == "bedrock":
        from app.core import bedrock
        from app.tutor.adapters.bedrock import BedrockModel

        region = bedrock.region()
        if region is None:
            raise ValueError("bedrock is not set up")
        return BedrockModel(model, region)
    if api_key is None:
        raise ValueError("missing key")
    if provider == "anthropic":
        from app.tutor.adapters.anthropic import AnthropicModel

        return AnthropicModel(model, api_key, web=web, long_answer=research)
    if provider == "gemini":
        from app.tutor.adapters.gemini import GeminiModel

        return GeminiModel(model, api_key, web=web)
    raise ValueError("unknown provider")
