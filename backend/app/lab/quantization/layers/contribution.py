"""Pure contribution math: per-token cosine, expert routing and a streaming sum."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from app.lab.quantization.layers.schemas import LayerContribution

type FloatArray = NDArray[np.float64]
type IntArray = NDArray[np.int64]


@dataclass(frozen=True)
class AnalysisResult:
    """What a source returns: tokens run and one contribution per decoder block."""

    tokens: int
    layers: list[LayerContribution]


def _token_cosines(inputs: FloatArray, outputs: FloatArray) -> FloatArray:
    """Cosine of each token's input and output; both zero = 1, one zero = 0."""
    x = np.asarray(inputs, dtype=np.float64)
    y = np.asarray(outputs, dtype=np.float64)
    if x.shape != y.shape:
        raise ValueError(f"Hidden state shapes differ: {x.shape} vs {y.shape}")
    if x.ndim < 2 or x.shape[-1] == 0:
        raise ValueError("Hidden states must have shape (..., hidden_dim)")
    x2 = x.reshape(-1, x.shape[-1])
    y2 = y.reshape(-1, y.shape[-1])
    norm_x = np.linalg.norm(x2, axis=-1)
    norm_y = np.linalg.norm(y2, axis=-1)
    denom = norm_x * norm_y
    cos = np.zeros_like(denom)
    nonzero = denom > 0.0
    cos[nonzero] = np.clip(
        np.sum(x2 * y2, axis=-1)[nonzero] / denom[nonzero], -1.0, 1.0
    )
    cos[(norm_x == 0.0) & (norm_y == 0.0)] = 1.0
    return cos


def layer_contribution(inputs: FloatArray, outputs: FloatArray) -> float:
    """1 minus mean cosine similarity between input and output hidden states."""
    cos = _token_cosines(inputs, outputs)
    if cos.size == 0:
        raise ValueError("Hidden states contain no tokens")
    return float(1.0 - np.mean(cos))


def _top_k_counts(logits: FloatArray, top_k: int) -> IntArray:
    """How many times each expert is in a token's top-k."""
    flat = np.asarray(logits, dtype=np.float64)
    flat = flat.reshape(-1, flat.shape[-1])
    k = max(1, min(top_k, flat.shape[-1]))
    top = np.argsort(-flat, axis=-1)[:, :k]
    return np.bincount(top.reshape(-1), minlength=flat.shape[-1]).astype(np.int64)


def _shares(counts: IntArray) -> list[float]:
    total = float(counts.sum())
    return [float(c) / total for c in counts] if total > 0 else []


def expert_frequency(logits: FloatArray, top_k: int = 1) -> list[float]:
    """Share of routing selections assigned to each expert across tokens."""
    arr = np.asarray(logits, dtype=np.float64)
    if arr.ndim < 2 or arr.shape[-1] == 0:
        return []
    return _shares(_top_k_counts(arr, top_k))


class ContributionAccumulator:
    """Running cosine sum and token count per block, so memory never grows.

    Router logits are paired with blocks only when each forward pass gives
    exactly one tensor per block; any other count marks routing unknown.
    """

    def __init__(self, blocks: int, top_k: int = 1) -> None:
        self._sums = [0.0] * blocks
        self._counts = [0] * blocks
        self._top_k = top_k
        self._router: list[IntArray | None] = [None] * blocks
        self._router_aligned = True

    @property
    def tokens(self) -> int:
        return self._counts[0] if self._counts else 0

    def add(self, block: int, inputs: FloatArray, outputs: FloatArray) -> None:
        if not 0 <= block < len(self._sums):
            raise ValueError(f"Block {block} is out of range")
        cos = _token_cosines(inputs, outputs)
        self._sums[block] += float(np.sum(cos))
        self._counts[block] += int(cos.size)

    def add_router_logits(self, logits: Sequence[FloatArray | None]) -> None:
        if len(logits) != len(self._sums) or any(item is None for item in logits):
            self._router_aligned = False
            return
        for block, item in enumerate(logits):
            assert item is not None
            counts = _top_k_counts(item, self._top_k)
            previous = self._router[block]
            if previous is not None and previous.shape != counts.shape:
                self._router_aligned = False
                return
            self._router[block] = counts if previous is None else previous + counts

    def result(self) -> list[LayerContribution]:
        layers: list[LayerContribution] = []
        for block, (total, count) in enumerate(
            zip(self._sums, self._counts, strict=True)
        ):
            if count == 0:
                raise ValueError(f"Block {block} received no tokens")
            counts = self._router[block] if self._router_aligned else None
            layers.append(
                LayerContribution(
                    layer=block,
                    contribution=1.0 - total / count,
                    expert_frequency=None if counts is None else _shares(counts),
                )
            )
        return layers
