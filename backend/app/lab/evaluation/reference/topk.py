"""Top-k next-token probabilities of each position, plus the mass left outside them."""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt


@dataclass(frozen=True)
class TopK:
    """`ids` and `probs` are (n, k), sorted by probability; `residual` is (n,)."""

    ids: npt.NDArray[np.int32]
    probs: npt.NDArray[np.float64]
    residual: npt.NDArray[np.float64]


def top_k_with_residual(logits: npt.NDArray[np.floating], k: int = 128) -> TopK:
    """The `k` likeliest tokens of each row of `logits` (n, vocab), ties by lower id."""
    rows = np.asarray(logits, dtype=np.float64)
    shifted = rows - rows.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    probs = exp / exp.sum(axis=1, keepdims=True)
    k = min(k, probs.shape[1])
    # Stable sort on -probs keeps the lower id first among equal probabilities.
    ids = np.argsort(-probs, axis=1, kind="stable")[:, :k]
    top = np.take_along_axis(probs, ids, axis=1)
    residual = np.maximum(0.0, 1.0 - top.sum(axis=1))
    return TopK(ids.astype(np.int32), top, residual)
