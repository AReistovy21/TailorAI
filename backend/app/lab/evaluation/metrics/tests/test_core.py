"""P3.2: metrics of a candidate model against the P3.1 reference (hand-computed).

Every expected value is worked out on paper from exact fractions, not copied from
the code. The reference stores the top-k ids and probabilities of the original model
and the mass `R` left outside them; the candidate gives full logits.
"""

import numpy as np
import pytest

from app.core.errors import DomainError
from app.lab.evaluation.metrics.core import (
    KlSummary,
    kl_lower_bound,
    perplexity,
    summarize_kl,
    top1_agreement,
)
from app.lab.evaluation.reference.parquet import Reference, ReferenceMeta

META = ReferenceMeta("org/m", "d" * 64, "t" * 64, k=2, window=4)


def reference(
    ids: list[list[int]], probs: list[list[float]], residual: list[float]
) -> Reference:
    return Reference(
        meta=META,
        ids=np.array(ids, dtype=np.int32),
        probs=np.array(probs, dtype=np.float64),
        residual=np.array(residual, dtype=np.float64),
    )


def test_kl_given_the_same_distribution_is_zero() -> None:
    ref = reference([[0, 1]], [[0.5, 0.25]], [0.25])
    logits = np.log(np.array([[0.5, 0.25, 0.125, 0.125]]))
    assert kl_lower_bound(ref, logits).tolist() == pytest.approx([0.0], abs=1e-12)


def test_kl_given_a_shifted_distribution_matches_the_hand_computed_value() -> None:
    # P = (0.5, 0.3 | R 0.2), Q = (0.4, 0.4 | Rq 0.2)
    # 0.5 ln(0.5/0.4) + 0.3 ln(0.3/0.4) + 0.2 ln(0.2/0.2) = 0.02526715
    ref = reference([[0, 1]], [[0.5, 0.3]], [0.2])
    logits = np.log(np.array([[0.4, 0.4, 0.1, 0.1]]))
    assert kl_lower_bound(ref, logits).tolist() == pytest.approx(
        [0.02526715392], abs=1e-8
    )


def test_kl_is_a_lower_bound_of_the_full_divergence() -> None:
    # P = (0.5, 0.25, 0.125, 0.125), Q = (0.25, 0.25, 0.4, 0.1), top-2 kept.
    # bound = 0.5 ln 2 + 0.25 ln(0.25/0.25) + 0.25 ln(0.25/0.5) = 0.1732868
    # full KL = 0.2290727: the tail is merged into one bin, so the bound is smaller.
    ref = reference([[0, 1]], [[0.5, 0.25]], [0.25])
    logits = np.log(np.array([[0.25, 0.25, 0.4, 0.1]]))
    bound = kl_lower_bound(ref, logits)[0]
    assert bound == pytest.approx(0.1732867951, abs=1e-8)
    assert bound < 0.2290727


def test_kl_given_a_token_the_candidate_never_picks_is_large_but_finite() -> None:
    ref = reference([[0, 1]], [[0.5, 0.25]], [0.25])
    logits = np.array([[-1000.0, 0.0, 0.0, 0.0]])
    value = kl_lower_bound(ref, logits)[0]
    assert np.isfinite(value) and value > 10


def test_kl_given_wrong_shapes_raises() -> None:
    ref = reference([[0, 1]], [[0.5, 0.25]], [0.25])
    with pytest.raises(DomainError) as error:
        kl_lower_bound(ref, np.zeros((2, 4)))
    assert error.value.code == "metrics_invalid"


def test_summarize_given_five_values_gives_mean_median_and_p99() -> None:
    # p99 by linear interpolation: index 0.99 * 4 = 3.96 -> 3 + 0.96 * (4 - 3)
    summary = summarize_kl(np.array([0.0, 1.0, 2.0, 3.0, 4.0]))
    # approx stands in for each float field
    assert summary == KlSummary(
        mean=pytest.approx(2.0),  # type: ignore[arg-type]
        median=pytest.approx(2.0),  # type: ignore[arg-type]
        p99=pytest.approx(3.96),  # type: ignore[arg-type]
    )


def test_summarize_given_an_even_count_averages_the_middle_pair() -> None:
    # mean 4, median (2 + 3) / 2, p99 index 0.99 * 3 = 2.97 -> 3 + 0.97 * 7 = 9.79
    summary = summarize_kl(np.array([1.0, 2.0, 3.0, 10.0]))
    assert summary.mean == pytest.approx(4.0)
    assert summary.median == pytest.approx(2.5)
    assert summary.p99 == pytest.approx(9.79)


def test_summarize_given_no_values_raises() -> None:
    with pytest.raises(DomainError) as error:
        summarize_kl(np.array([]))
    assert error.value.code == "metrics_invalid"


def test_top1_given_two_of_three_equal_is_two_thirds() -> None:
    ref = reference([[0, 1], [2, 0], [1, 0]], [[0.9, 0.1]] * 3, [0.0] * 3)
    logits = np.array([[5.0, 0.0, 0.0], [0.0, 5.0, 0.0], [0.0, 5.0, 0.0]])
    assert top1_agreement(ref, logits) == pytest.approx(2 / 3)


def test_top1_given_a_tie_prefers_the_lower_id_like_the_reference() -> None:
    ref = reference([[0, 1]], [[0.5, 0.5]], [0.0])
    assert top1_agreement(ref, np.array([[1.0, 1.0, 0.0]])) == 1.0


def test_perplexity_given_a_uniform_model_is_the_vocabulary_size() -> None:
    assert perplexity(np.zeros((3, 4)), np.array([0, 1, 2])) == pytest.approx(4.0)


def test_perplexity_given_two_positions_matches_the_hand_computed_value() -> None:
    # nll = (ln 2 + ln(1/0.75)) / 2 = 0.4904146; exp = sqrt(8/3) = 1.6329932
    logits = np.log(np.array([[0.5, 0.5], [0.25, 0.75]]))
    assert perplexity(logits, np.array([0, 1])) == pytest.approx(1.6329931619)


def test_perplexity_given_mismatched_lengths_raises() -> None:
    with pytest.raises(DomainError) as error:
        perplexity(np.zeros((3, 4)), np.array([0, 1]))
    assert error.value.code == "metrics_invalid"
