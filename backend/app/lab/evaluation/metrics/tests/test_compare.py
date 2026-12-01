"""P3.2: compare a candidate `LogitsSource` with a reference, window by window.

Vocabulary of 4, window 2, tokens [0, 1, 2, 3]. Row t is the distribution after token t.
The candidate equals the original except after token 2, where it prefers token 0.
"""

import numpy as np
import numpy.typing as npt
import pytest

from app.core.errors import DomainError
from app.lab.evaluation.metrics.compare import Comparison, compare
from app.lab.evaluation.reference.parquet import Reference, ReferenceMeta
from app.lab.evaluation.reference.topk import top_k_with_residual

ORIGINAL = np.log(
    np.array(
        [
            [0.5, 0.25, 0.125, 0.125],
            [0.125, 0.5, 0.25, 0.125],
            [0.125, 0.125, 0.5, 0.25],
            [0.25, 0.125, 0.125, 0.5],
        ]
    )
)
CANDIDATE = ORIGINAL.copy()
CANDIDATE[2] = np.log([0.5, 0.125, 0.25, 0.125])
HASH = "a" * 64
TOKENS = [0, 1, 2, 3]


class Source:
    """A `LogitsSource` that answers from a fixed table, one row per token id."""

    def __init__(
        self, table: npt.NDArray[np.float64], tokenizer_hash: str = HASH
    ) -> None:
        self.table = table
        self._hash = tokenizer_hash
        self.calls: list[list[int]] = []

    @property
    def tokenizer_hash(self) -> str:
        return self._hash

    def logits(self, token_ids: list[int]) -> npt.NDArray[np.floating]:
        self.calls.append(list(token_ids))
        return self.table[token_ids]


def make_reference(window: int = 2) -> Reference:
    top = top_k_with_residual(ORIGINAL, k=2)
    meta = ReferenceMeta("org/m", "d" * 64, HASH, k=2, window=window)
    return Reference(meta, top.ids, top.probs, top.residual)


def test_compare_gives_the_hand_computed_metrics() -> None:
    result = compare(make_reference(), Source(CANDIDATE), TOKENS)
    # only row 2 differs: 0.5 ln 2 + 0.25 ln 2 + 0.25 ln(0.25/0.625) = 0.29078771
    assert isinstance(result, Comparison)
    assert result.positions == 4
    assert result.kl.mean == pytest.approx(0.29078771 / 4, abs=1e-8)
    assert result.kl.median == pytest.approx(0.0, abs=1e-12)
    assert result.kl.p99 == pytest.approx(0.97 * 0.29078771, abs=1e-8)
    assert result.top1_agreement == pytest.approx(0.75)
    assert result.retention == pytest.approx(0.75)  # retention is the Top-1 agreement
    # next-token probabilities of rows 0, 1, 2 (row 3 has no next token):
    # 0.25, 0.25, 0.125 -> exp((ln 4 + ln 4 + ln 8) / 3) = 128 ** (1 / 3)
    assert result.perplexity == pytest.approx(128 ** (1 / 3))


def test_compare_given_the_original_as_candidate_is_perfect() -> None:
    result = compare(make_reference(), Source(ORIGINAL), TOKENS)
    assert result.kl.mean == pytest.approx(0.0, abs=1e-12)
    assert result.top1_agreement == 1.0


def test_compare_runs_the_candidate_on_the_windows_of_the_reference() -> None:
    source = Source(CANDIDATE)
    compare(make_reference(window=2), source, TOKENS)
    assert source.calls == [[0, 1], [2, 3]]


def test_compare_given_another_tokenizer_hash_is_blocked_before_any_run() -> None:
    source = Source(CANDIDATE, tokenizer_hash="b" * 64)
    with pytest.raises(DomainError) as error:
        compare(make_reference(), source, TOKENS)
    assert error.value.code == "tokenizer_mismatch"
    assert source.calls == []


def test_compare_given_a_different_number_of_tokens_raises() -> None:
    with pytest.raises(DomainError) as error:
        compare(make_reference(), Source(CANDIDATE), [0, 1, 2])
    assert error.value.code == "reference_mismatch"
