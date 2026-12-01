"""P3.3: percentiles and the timing of one streamed request (hand-computed).

Percentiles use linear interpolation: for n sorted values the p-th percentile sits at
index p/100 * (n - 1).
"""

import pytest

from app.core.errors import DomainError
from app.lab.evaluation.speed.stats import Percentiles, percentiles
from app.lab.evaluation.speed.timing import RequestTiming, timing_from_events


def test_percentiles_given_one_to_ten_match_the_hand_computed_values() -> None:
    # n = 10: p50 -> idx 4.5 = 5.5; p90 -> 8.1 = 9.1; p95 -> 8.55 = 9.55;
    # p99 -> 8.91 = 9.91
    result = percentiles([float(v) for v in range(1, 11)])
    assert result == Percentiles(
        p50=pytest.approx(5.5),  # type: ignore[arg-type]  # approx stands in for a float
        p90=pytest.approx(9.1),  # type: ignore[arg-type]
        p95=pytest.approx(9.55),  # type: ignore[arg-type]
        p99=pytest.approx(9.91),  # type: ignore[arg-type]
    )


def test_percentiles_ignores_the_order_of_the_input() -> None:
    assert percentiles([3.0, 1.0, 2.0]) == percentiles([1.0, 2.0, 3.0])


def test_percentiles_given_one_value_repeats_it() -> None:
    assert percentiles([0.25]) == Percentiles(0.25, 0.25, 0.25, 0.25)


def test_percentiles_given_no_values_raises() -> None:
    with pytest.raises(DomainError) as error:
        percentiles([])
    assert error.value.code == "metrics_invalid"


def test_timing_given_four_tokens_matches_the_hand_computed_values() -> None:
    # start 0, tokens at 0.5, 0.7, 0.9, 1.1: ttft 0.5, tpot (1.1 - 0.5) / 3 = 0.2
    timing = timing_from_events(0.0, [0.5, 0.7, 0.9, 1.1])
    assert timing == RequestTiming(
        ttft_s=pytest.approx(0.5),  # type: ignore[arg-type]
        tpot_s=pytest.approx(0.2),  # type: ignore[arg-type]
        output_tokens=4,
        total_s=pytest.approx(1.1),  # type: ignore[arg-type]
    )


def test_timing_given_one_token_has_no_tpot() -> None:
    timing = timing_from_events(1.0, [1.4])
    assert timing.ttft_s == pytest.approx(0.4)
    assert timing.tpot_s is None and timing.output_tokens == 1


def test_timing_given_no_token_raises() -> None:
    with pytest.raises(DomainError) as error:
        timing_from_events(0.0, [])
    assert error.value.code == "engine_no_tokens"


def test_timing_given_times_that_go_backwards_raises() -> None:
    with pytest.raises(DomainError) as error:
        timing_from_events(0.0, [0.5, 0.4])
    assert error.value.code == "metrics_invalid"
