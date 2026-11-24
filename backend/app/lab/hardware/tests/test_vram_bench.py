import importlib
from collections.abc import Iterator
from types import ModuleType

import pytest
import torch

from app.lab.hardware import profiler, vram_bench

N = 10_000  # not a multiple of the block size: the tail needs its mask


@pytest.fixture
def kernels(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """The real Triton kernels run by Triton's CPU interpreter."""
    monkeypatch.setenv("TRITON_INTERPRET", "1")
    module = importlib.import_module("app.lab.hardware.triton_kernels")
    yield importlib.reload(module)
    monkeypatch.delenv("TRITON_INTERPRET")
    importlib.reload(module)


def test_copy_given_a_buffer_writes_the_same_values(kernels: ModuleType) -> None:
    source = torch.randn(N)
    target = torch.zeros(N)

    kernels.copy(source, target)

    assert torch.equal(target, source)


def test_triad_given_three_buffers_matches_the_pytorch_reference(
    kernels: ModuleType,
) -> None:
    b, c = torch.randn(N), torch.randn(N)
    a = torch.zeros(N)

    kernels.triad(a, b, c, 3.0)

    assert torch.allclose(a, b + 3.0 * c)


def test_gbs_given_bytes_and_milliseconds_returns_gigabytes_per_second() -> None:
    assert vram_bench.gbs(moved_bytes=2_000_000_000, milliseconds=1000.0) == 2.0


def test_benchmark_given_no_cuda_returns_none() -> None:
    # The real torch of this machine may be a CPU build: then there is no GPU.
    if torch.cuda.is_available():
        pytest.skip("this machine has a CUDA GPU; the real run is tested below")
    assert vram_bench.benchmark_bandwidth_triton() is None


def test_benchmark_given_missing_library_returns_none() -> None:
    def missing(name: str) -> ModuleType:
        raise ImportError(name)

    assert vram_bench.benchmark_bandwidth_triton(missing) is None


@pytest.mark.skipif(
    not torch.cuda.is_available(),
    reason="needs a CUDA GPU and a PyTorch build with CUDA",
)
def test_benchmark_given_a_cuda_gpu_returns_a_plausible_bandwidth() -> None:
    gbs = vram_bench.benchmark_bandwidth_triton()

    assert gbs is not None and 10 < gbs < 10_000


def test_measure_bandwidth_given_triton_value_skips_the_pytorch_test(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(profiler, "benchmark_bandwidth_triton", lambda: 300.0)
    monkeypatch.setattr(profiler, "benchmark_bandwidth_gbs", lambda: 1 / 0)

    assert profiler.measure_bandwidth() == 300.0


def test_measure_bandwidth_given_no_triton_value_uses_the_pytorch_test(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(profiler, "benchmark_bandwidth_triton", lambda: None)
    monkeypatch.setattr(profiler, "benchmark_bandwidth_gbs", lambda: 250.0)

    assert profiler.measure_bandwidth() == 250.0
