from types import ModuleType, SimpleNamespace

import pytest

from app.lab.hardware.bandwidth import (
    BENCH_BUFFER_BYTES,
    BENCH_COPIES,
    bandwidth_from_throughput,
    benchmark_bandwidth_gbs,
    lookup_bandwidth_gbs,
    refine,
    resolve_bandwidth,
)

TABLE = {"NVIDIA GeForce RTX 3060 Laptop GPU": 336.0}


def _fake_torch(elapsed_ms: float, cuda: bool = True) -> ModuleType:
    class Tensor:
        def copy_(self, other: object) -> None:
            return None

    class Event:
        def __init__(self, enable_timing: bool) -> None:
            pass

        def record(self) -> None:
            return None

        def elapsed_time(self, other: object) -> float:
            return elapsed_ms

    torch = ModuleType("torch")
    torch.cuda = SimpleNamespace(  # type: ignore[attr-defined]  # test double
        is_available=lambda: cuda, synchronize=lambda: None, Event=Event
    )
    torch.empty = lambda *args, **kwargs: Tensor()  # type: ignore[attr-defined]
    torch.empty_like = lambda tensor: Tensor()  # type: ignore[attr-defined]
    torch.uint8 = object()  # type: ignore[attr-defined]
    return torch


def test_lookup_given_known_name_in_other_case_returns_bandwidth() -> None:
    assert lookup_bandwidth_gbs("nvidia geforce rtx 3060 laptop gpu ", TABLE) == 336.0


def test_lookup_given_unknown_gpu_returns_none() -> None:
    assert lookup_bandwidth_gbs("NVIDIA GeForce RTX 9999", TABLE) is None


def test_benchmark_given_known_timing_returns_bytes_moved_over_time() -> None:
    # 100 ms for 50 copies of 256 MiB, each read and written.
    gbs = benchmark_bandwidth_gbs(lambda name: _fake_torch(elapsed_ms=100.0))

    expected = 2 * BENCH_BUFFER_BYTES * BENCH_COPIES / 0.1 / 1e9
    assert gbs == pytest.approx(expected)


def test_benchmark_given_no_torch_returns_none() -> None:
    def missing(name: str) -> ModuleType:
        raise ImportError(name)

    assert benchmark_bandwidth_gbs(missing) is None


def test_benchmark_given_no_cuda_returns_none() -> None:
    assert benchmark_bandwidth_gbs(lambda name: _fake_torch(1.0, cuda=False)) is None


def test_benchmark_given_zero_elapsed_time_returns_none() -> None:
    assert benchmark_bandwidth_gbs(lambda name: _fake_torch(0.0)) is None


def test_bandwidth_from_throughput_given_50_tokens_per_s_on_5_4_gb_returns_337_5() -> (
    None
):
    # 50 tok/s * 5.4 GB per token / 0.80 efficiency
    assert bandwidth_from_throughput(50, 5_400_000_000) == pytest.approx(337.5)


def test_refine_given_no_previous_value_returns_the_measurement() -> None:
    assert refine(None, 300.0) == 300.0


def test_refine_given_previous_value_returns_the_mean() -> None:
    assert refine(300.0, 340.0) == 320.0


def test_resolve_given_all_sources_prefers_measured_then_benchmark_then_lookup() -> (
    None
):
    name = "NVIDIA GeForce RTX 3060 Laptop GPU"

    assert resolve_bandwidth(
        name, measured=310.0, benchmark=lambda: 330.0, table=TABLE
    ) == (310.0, "measured")
    assert resolve_bandwidth(
        name, measured=None, benchmark=lambda: 330.0, table=TABLE
    ) == (330.0, "benchmark")
    assert resolve_bandwidth(
        name, measured=None, benchmark=lambda: None, table=TABLE
    ) == (336.0, "lookup")


def test_resolve_given_no_source_returns_none() -> None:
    assert resolve_bandwidth(
        "Unknown", measured=None, benchmark=lambda: None, table=TABLE
    ) == (None, None)
