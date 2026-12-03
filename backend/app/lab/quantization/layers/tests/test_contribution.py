"""P5.2: pure contribution math and the streaming accumulator (no DB, no torch)."""

import numpy as np
import pytest

from app.lab.quantization.layers.contribution import (
    ContributionAccumulator,
    expert_frequency,
    layer_contribution,
)


def test_layer_contribution_given_identical_vectors_returns_zero() -> None:
    x = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    assert layer_contribution(x, x) == pytest.approx(0.0, abs=1e-9)


def test_layer_contribution_given_scaled_vectors_returns_zero() -> None:
    x = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float64)
    assert layer_contribution(x, 5.0 * x) == pytest.approx(0.0, abs=1e-9)


def test_layer_contribution_given_orthogonal_vectors_returns_one() -> None:
    x = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    y = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.float64)
    assert layer_contribution(x, y) == pytest.approx(1.0, abs=1e-9)


def test_layer_contribution_given_opposite_vectors_returns_two() -> None:
    x = np.array([[1.0, 0.0], [0.0, -2.0]], dtype=np.float64)
    assert layer_contribution(x, -x) == pytest.approx(2.0, abs=1e-9)


def test_layer_contribution_given_mixed_tokens_returns_mean_contribution() -> None:
    x = np.array([[1.0, 0.0], [1.0, 0.0]], dtype=np.float64)
    y = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    assert layer_contribution(x, y) == pytest.approx(0.5, abs=1e-9)


def test_layer_contribution_given_zero_vectors_handles_boundary() -> None:
    zero = np.array([[0.0, 0.0]], dtype=np.float64)
    nonzero = np.array([[1.0, 0.0]], dtype=np.float64)
    assert layer_contribution(zero, zero) == pytest.approx(0.0, abs=1e-9)
    assert layer_contribution(zero, nonzero) == pytest.approx(1.0, abs=1e-9)


def test_expert_frequency_given_router_logits_returns_per_expert_share() -> None:
    logits = np.array(
        [[3.0, 1.0, 0.0], [2.0, 0.5, 0.1], [0.1, 4.0, 0.2], [0.0, 0.1, 5.0]],
        dtype=np.float64,
    )
    assert expert_frequency(logits, top_k=1) == pytest.approx([0.5, 0.25, 0.25])
    assert expert_frequency(logits, top_k=2) == pytest.approx([0.25, 0.5, 0.25])


# --- Streaming accumulator ---


def test_accumulator_given_any_batch_split_matches_one_batch() -> None:
    rng = np.random.default_rng(7)
    x = rng.normal(size=(100, 8))
    y = rng.normal(size=(100, 8))

    whole = ContributionAccumulator(blocks=1)
    whole.add(0, x, y)
    split = ContributionAccumulator(blocks=1)
    for start, end in ((0, 7), (7, 50), (50, 99), (99, 100)):
        split.add(0, x[start:end], y[start:end])

    expected = layer_contribution(x, y)
    assert whole.result()[0].contribution == pytest.approx(expected, abs=1e-9)
    assert split.result()[0].contribution == pytest.approx(expected, abs=1e-9)
    assert split.tokens == 100


def test_accumulator_given_three_dims_flattens_tokens() -> None:
    x = np.array([[[1.0, 0.0], [1.0, 0.0]]], dtype=np.float64)
    y = np.array([[[1.0, 0.0], [0.0, 1.0]]], dtype=np.float64)
    acc = ContributionAccumulator(blocks=1)
    acc.add(0, x, y)
    assert acc.result()[0].contribution == pytest.approx(0.5, abs=1e-9)


def test_accumulator_given_zero_vectors_handles_boundary() -> None:
    acc = ContributionAccumulator(blocks=2)
    zero = np.zeros((1, 2))
    acc.add(0, zero, zero)
    acc.add(1, zero, np.array([[1.0, 0.0]]))
    layers = acc.result()
    assert layers[0].contribution == pytest.approx(0.0, abs=1e-9)
    assert layers[1].contribution == pytest.approx(1.0, abs=1e-9)


def test_accumulator_given_shape_mismatch_raises() -> None:
    acc = ContributionAccumulator(blocks=1)
    with pytest.raises(ValueError):
        acc.add(0, np.zeros((2, 4)), np.zeros((2, 3)))


def test_accumulator_given_block_out_of_range_raises() -> None:
    acc = ContributionAccumulator(blocks=2)
    with pytest.raises(ValueError):
        acc.add(2, np.ones((1, 2)), np.ones((1, 2)))


def test_accumulator_given_block_without_tokens_raises_on_result() -> None:
    acc = ContributionAccumulator(blocks=2)
    acc.add(0, np.ones((1, 2)), np.ones((1, 2)))
    with pytest.raises(ValueError):
        acc.result()


def test_accumulator_returns_one_contribution_per_block_in_order() -> None:
    acc = ContributionAccumulator(blocks=3)
    for block in (2, 0, 1):
        acc.add(block, np.ones((1, 2)), np.ones((1, 2)))
    assert [item.layer for item in acc.result()] == [0, 1, 2]
    assert all(item.expert_frequency is None for item in acc.result())


def test_accumulator_given_one_router_tensor_per_block_sets_frequency() -> None:
    acc = ContributionAccumulator(blocks=2, top_k=1)
    for block in range(2):
        acc.add(block, np.ones((2, 2)), np.ones((2, 2)))
    acc.add_router_logits(
        (np.array([[3.0, 1.0], [0.0, 2.0]]), np.array([[3.0, 1.0], [2.0, 0.0]]))
    )
    acc.add_router_logits(
        (np.array([[3.0, 1.0], [0.0, 2.0]]), np.array([[3.0, 1.0], [2.0, 0.0]]))
    )
    layers = acc.result()
    assert layers[0].expert_frequency == pytest.approx([0.5, 0.5])
    assert layers[1].expert_frequency == pytest.approx([1.0, 0.0])


def test_accumulator_given_three_blocks_and_two_router_tensors_sets_all_null() -> (
    None
):
    acc = ContributionAccumulator(blocks=3, top_k=1)
    for block in range(3):
        acc.add(block, np.ones((2, 2)), np.ones((2, 2)))
    acc.add_router_logits(
        (np.array([[3.0, 1.0], [0.0, 2.0]]), np.array([[3.0, 1.0], [2.0, 0.0]]))
    )
    assert all(item.expert_frequency is None for item in acc.result())


def test_accumulator_given_mismatch_in_any_pass_sets_all_null() -> None:
    acc = ContributionAccumulator(blocks=1, top_k=1)
    acc.add(0, np.ones((2, 2)), np.ones((2, 2)))
    acc.add_router_logits((np.array([[3.0, 1.0], [0.0, 2.0]]),))
    acc.add_router_logits(())
    assert acc.result()[0].expert_frequency is None
