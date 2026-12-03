"""What every inference engine adapter must implement."""

import math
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
    # None: the engine's own default.
    temperature: float | None = None
    # A system turn before the prompt; only with chat=True.
    system_prompt: str | None = None
    # GBNF the output must follow; None: free text. Only for engines that declare
    # supports_grammar (the generation service checks it).
    grammar: str | None = None

    def __post_init__(self) -> None:
        if self.temperature is not None and not 0 <= self.temperature < math.inf:
            raise ValueError("temperature must be a finite number >= 0")
        if self.system_prompt is None:
            return
        if not self.system_prompt:
            raise ValueError("system_prompt must not be empty")
        if not self.chat:
            raise ValueError("system_prompt needs chat=True")

    def messages(self) -> list[dict[str, str]]:
        """The chat turns: the system one when given, then the prompt."""
        user = {"role": "user", "content": self.prompt}
        if self.system_prompt is None:
            return [user]
        return [{"role": "system", "content": self.system_prompt}, user]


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
