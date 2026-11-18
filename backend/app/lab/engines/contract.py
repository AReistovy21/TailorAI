"""What every inference engine adapter must implement."""

from collections.abc import Callable, Generator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class TokenLogprob:
    token: str
    logprob: float


@dataclass(frozen=True)
class TokenEvent:
    text: str
    logprobs: tuple[TokenLogprob, ...] = ()


@dataclass(frozen=True)
class GenerationRequest:
    prompt: str
    max_tokens: int
    top_logprobs: int = 0


class InferenceEngine(Protocol):
    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        """Yield tokens as they are produced; closing the iterator cancels."""
        ...

    def close(self) -> None:
        """Release the model, subprocess or connection."""
        ...


# Arguments: model reference (a path or a served model name) and context length.
type EngineFactory = Callable[[str, int], InferenceEngine]
