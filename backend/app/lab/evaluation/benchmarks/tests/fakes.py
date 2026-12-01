"""A character-level `TextLogitsSource` whose next-token odds are exact fractions."""

from fractions import Fraction

import numpy as np
import numpy.typing as npt

ALPHABET = "abc "

# P(next | current): rows and columns follow ALPHABET; every row sums to 1.
_H, _Q, _E = Fraction(1, 2), Fraction(1, 4), Fraction(1, 8)
TABLE: dict[str, dict[str, Fraction]] = {
    "a": {"a": _H, "b": _Q, "c": _E, " ": _E},
    "b": {"a": _E, "b": _H, "c": _Q, " ": _E},
    "c": {"a": _Q, "b": _E, "c": _H, " ": _E},
    " ": {"a": _H, "b": _E, "c": _E, " ": _Q},
}


class CharSource:
    """Bigram model over ALPHABET; refuses inputs longer than `max_length`."""

    def __init__(self, max_length: int = 64, start_token_id: int | None = None) -> None:
        self._max_length = max_length
        self._start_token_id = start_token_id
        self.calls: list[list[int]] = []

    @property
    def tokenizer_hash(self) -> str:
        return "c" * 64

    @property
    def max_length(self) -> int:
        return self._max_length

    @property
    def start_token_id(self) -> int | None:
        return self._start_token_id

    def encode(self, text: str) -> list[int]:
        return [ALPHABET.index(char) for char in text]

    def logits(self, token_ids: list[int]) -> npt.NDArray[np.float32]:
        if len(token_ids) > self._max_length:
            raise ValueError("input longer than the context window")
        self.calls.append(list(token_ids))
        rows = [
            [float(TABLE[ALPHABET[t]][nxt]) for nxt in ALPHABET] for t in token_ids
        ]
        return np.log(np.asarray(rows, dtype=np.float64)).astype(np.float32)
