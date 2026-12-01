"""Metrics of a candidate model's logits against the top-k reference of the original."""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from app.core.errors import DomainError
from app.lab.evaluation.reference.parquet import Reference

# shortcut: a probability the candidate gives as 0 is floored here, so the KL of a
# token it never picks is large but finite; upgrade if reports need a real infinity
_FLOOR = 1e-12


@dataclass(frozen=True)
class KlSummary:
    mean: float
    median: float
    p99: float


def _invalid(message: str) -> DomainError:
    return DomainError("metrics_invalid", message)


def _log_softmax(logits: npt.NDArray[np.floating]) -> npt.NDArray[np.float64]:
    rows = np.asarray(logits, dtype=np.float64)
    shifted = rows - rows.max(axis=1, keepdims=True)
    return shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))


def _check_rows(ref: Reference, cand_logits: npt.NDArray[np.floating]) -> None:
    if cand_logits.ndim != 2 or cand_logits.shape[0] != ref.ids.shape[0]:
        raise _invalid("The candidate logits do not have one row per reference row.")
    if ref.ids.size and int(ref.ids.max()) >= cand_logits.shape[1]:
        raise _invalid("The reference has token ids outside the candidate vocabulary.")


def _xlogy_ratio(
    p: npt.NDArray[np.float64], q: npt.NDArray[np.float64]
) -> npt.NDArray[np.float64]:
    """`p log(p / q)`, 0 where `p` is 0, with `q` floored."""
    safe_p = np.where(p > 0, p, 1.0)
    terms = p * (np.log(safe_p) - np.log(np.maximum(q, _FLOOR)))
    return np.where(p > 0, terms, 0.0)


def kl_lower_bound(
    ref: Reference, cand_logits: npt.NDArray[np.floating]
) -> npt.NDArray[np.float64]:
    """Per-position KL(P || Q) over the top-k ids plus one bin for the rest."""
    _check_rows(ref, cand_logits)
    q_top = np.exp(np.take_along_axis(_log_softmax(cand_logits), ref.ids, axis=1))
    q_rest = np.maximum(0.0, 1.0 - q_top.sum(axis=1))
    top = _xlogy_ratio(ref.probs.astype(np.float64), q_top).sum(axis=1)
    rest = _xlogy_ratio(ref.residual.astype(np.float64), q_rest)
    return np.asarray(top + rest, dtype=np.float64)


def summarize_kl(values: npt.NDArray[np.floating]) -> KlSummary:
    if values.size == 0:
        raise _invalid("There are no KL values to summarize.")
    return KlSummary(
        mean=float(np.mean(values)),
        median=float(np.median(values)),
        p99=float(np.percentile(values, 99)),
    )


def top1_agreement(ref: Reference, cand_logits: npt.NDArray[np.floating]) -> float:
    """Share of positions where the candidate's top token is the original's."""
    _check_rows(ref, cand_logits)
    if ref.ids.shape[0] == 0:
        raise _invalid("There are no positions to compare.")
    # np.argmax returns the first maximum: ties go to the lower id, like the reference
    return float(np.mean(np.argmax(cand_logits, axis=1) == ref.ids[:, 0]))


def perplexity(
    cand_logits: npt.NDArray[np.floating], next_ids: npt.NDArray[np.integer]
) -> float:
    """exp of the mean negative log-likelihood of the true next tokens."""
    if cand_logits.ndim != 2 or cand_logits.shape[0] != len(next_ids):
        raise _invalid("The logits and the next tokens do not have the same length.")
    if len(next_ids) == 0:
        raise _invalid("There are no next tokens to measure perplexity on.")
    picked = _log_softmax(cand_logits)[np.arange(len(next_ids)), next_ids]
    return float(np.exp(-picked.mean()))
