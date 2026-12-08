"""The port between the tutor loop and a language model provider."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Protocol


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


class ChatModel(Protocol):
    """One model turn: text pieces and tool calls, as they arrive.

    Messages are the internal dicts: `{"role":"user","content"}`,
    `{"role":"assistant","content","toolCalls":[{"id","name","args"}]}` and
    `{"role":"tool","toolCallId","content"}`. Tools are
    `{"name","description","parameters"}` with a JSON-schema `parameters`.
    """

    def stream(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[TextDelta | ToolCall | Usage]: ...


def build_model(provider: str, model: str, api_key: str | None) -> ChatModel:
    """The adapter of a provider; the SDK is imported only when it streams."""
    if provider == "claude_code":
        from app.tutor.adapters.claude_code import ClaudeCodeModel

        return ClaudeCodeModel(model)
    if api_key is None:
        raise ValueError("missing key")
    if provider == "anthropic":
        from app.tutor.adapters.anthropic import AnthropicModel

        return AnthropicModel(model, api_key)
    if provider == "gemini":
        from app.tutor.adapters.gemini import GeminiModel

        return GeminiModel(model, api_key)
    raise ValueError("unknown provider")
