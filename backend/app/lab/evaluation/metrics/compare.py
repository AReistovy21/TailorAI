"""Compare a candidate model with the reference of the original, on the same windows."""

from dataclasses import dataclass

import numpy as np

from app.core.errors import DomainError
from app.lab.evaluation.metrics.core import (
    KlSummary,
    kl_lower_bound,
    perplexity,
    summarize_kl,
    top1_agreement,
)
from app.lab.evaluation.reference.builder import LogitsSource
from app.lab.evaluation.reference.parquet import Reference


@dataclass(frozen=True)
class Comparison:
    kl: KlSummary
    top1_agreement: float
    retention: float
    perplexity: float
    positions: int


def _check_inputs(ref: Reference, source: LogitsSource, token_ids: list[int]) -> None:
    if source.tokenizer_hash != ref.meta.tokenizer_hash:
        raise DomainError(
            "tokenizer_mismatch",
            "The candidate uses another tokenizer than the reference.",
        )
    if len(token_ids) != ref.ids.shape[0]:
        raise DomainError(
            "reference_mismatch",
            "The number of tokens does not match the rows of the reference.",
        )
    # otherwise the KL would measure the dtype, not the quantization
    source_dtype = getattr(source, "dtype", None)
    if None not in (ref.meta.dtype, source_dtype) and ref.meta.dtype != source_dtype:
        raise DomainError(
            "dtype_mismatch",
            f"The reference was computed in {ref.meta.dtype} and the candidate"
            f" runs in {source_dtype}.",
        )


def compare(ref: Reference, source: LogitsSource, token_ids: list[int]) -> Comparison:
    """Run `source` on the reference windows and measure it against the reference."""
    _check_inputs(ref, source, token_ids)
    window = ref.meta.window
    logits = np.concatenate(
        [
            np.asarray(source.logits(token_ids[start : start + window]))
            for start in range(0, len(token_ids), window)
        ]
    )
    top1 = top1_agreement(ref, logits)
    # row i predicts token i + 1; the last row has no next token
    ppl = perplexity(logits[:-1], np.asarray(token_ids[1:]))
    return Comparison(
        kl=summarize_kl(kl_lower_bound(ref, logits)),
        top1_agreement=top1,
        retention=top1,
        perplexity=ppl,
        positions=len(token_ids),
    )
