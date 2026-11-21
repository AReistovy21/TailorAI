"""What every inference engine adapter must implement."""

from collections.abc import Callable, Generator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from app.lab.engines.registry import EngineRegistry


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
    # True: send the prompt as one user turn through the model's own chat template,
    # when the engine finds one; False: the prompt is the raw text to continue.
    chat: bool = False


class InferenceEngine(Protocol):
    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        """Yield tokens as they are produced; closing the iterator cancels."""
        ...

    def close(self) -> None:
        """Release the model, subprocess or connection."""
        ...


class EngineRegistrar(Protocol):
    """Each adapter sub-package exposes one of these as `register`."""

    def __call__(self, registry: "EngineRegistry") -> None: ...


# Arguments: model reference (a path or a served model name) and context length.
type EngineFactory = Callable[[str, int], InferenceEngine]
