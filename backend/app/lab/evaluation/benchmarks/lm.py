"""lm-eval's `LM` over any source of next-token logits that can also tokenize text."""

from typing import Protocol

import numpy as np
from lm_eval.api.instance import Instance  # type: ignore[import-untyped]  # lm-eval ships no type hints
from lm_eval.api.model import LM  # type: ignore[import-untyped]  # lm-eval ships no type hints

from app.core.errors import DomainError
from app.lab.evaluation.metrics.core import _log_softmax
from app.lab.evaluation.reference.builder import LogitsSource


class TextLogitsSource(LogitsSource, Protocol):
    """A `LogitsSource` that also turns text into its token ids."""

    @property
    def max_length(self) -> int:
        """The longest input `logits` accepts."""
        ...

    @property
    def start_token_id(self) -> int | None:
        """The token put before an empty context, if the model has one."""
        ...

    def encode(self, text: str) -> list[int]:
        """Token ids of `text`, without special tokens."""
        ...


class LogitsSourceLM(LM):  # type: ignore[misc]  # LM is untyped, so a subclass of Any
    """Scores multiple choice requests by log-likelihood; no generation."""

    def __init__(self, source: TextLogitsSource) -> None:
        super().__init__()
        self._source = source

    def loglikelihood(self, requests: list[Instance]) -> list[tuple[float, bool]]:
        # shortcut: one forward pass per request; batch if large runs are slow
        return [self._score(*self._encode_pair(*r.args)) for r in requests]

    def loglikelihood_rolling(self, requests: list[Instance]) -> list[float]:
        raise NotImplementedError("Rolling log-likelihood tasks are not supported.")

    def generate_until(self, requests: list[Instance]) -> list[str]:
        raise NotImplementedError("Generation tasks are blocked in this step.")

    def _encode_pair(
        self, context: str, continuation: str
    ) -> tuple[list[int], list[int]]:
        """Same split as lm-eval's causal models."""
        if not context:
            tokens = self._source.encode(continuation)
            start = self._source.start_token_id
            if start is None or tokens[:1] == [start]:
                return tokens[:1], tokens[1:]
            return [start], tokens
        spaces = len(context) - len(context.rstrip())
        if spaces:  # keep the word boundary with the continuation
            context, continuation = context[:-spaces], context[-spaces:] + continuation
        context_ids = self._source.encode(context)
        return context_ids, self._source.encode(context + continuation)[
            len(context_ids) :
        ]

    def _score(self, context: list[int], continuation: list[int]) -> tuple[float, bool]:
        if not continuation:
            return 0.0, True
        window = self._source.max_length
        if len(continuation) > window:
            raise DomainError(
                "benchmark_input_too_long",
                "An answer is longer than the model's context window.",
            )
        # left-truncate; the last token is only predicted, never fed
        tokens = (context + continuation)[-(window + 1) :][:-1]
        rows = _log_softmax(self._source.logits(tokens))[-len(continuation) :]
        picked = rows[np.arange(len(continuation)), continuation]
        is_greedy = bool((rows.argmax(axis=1) == continuation).all())
        return float(picked.sum()), is_greedy
