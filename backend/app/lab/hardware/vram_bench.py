"""GPU memory bandwidth measured with Triton copy and triad kernels (P1.28)."""

import statistics
from collections.abc import Callable
from importlib import import_module
from types import ModuleType

from app.lab.hardware.benchmark import BENCH_BUFFER_BYTES, Importer
from app.lab.hardware.calibration import BYTES_PER_GB

RUNS: int = 50
WARMUPS: int = 5
FLOAT_BYTES: int = 4


def gbs(moved_bytes: int, milliseconds: float) -> float:
    return moved_bytes / (milliseconds / 1000) / BYTES_PER_GB


def _median_ms(torch: ModuleType, launch: Callable[[], None]) -> float:
    for _ in range(WARMUPS):
        launch()
    torch.cuda.synchronize()
    times: list[float] = []
    for _ in range(RUNS):
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)
        start.record()
        launch()
        end.record()
        end.synchronize()
        times.append(float(start.elapsed_time(end)))
    return statistics.median(times)


def benchmark_bandwidth_triton(importer: Importer = import_module) -> float | None:
    """Best of copy and triad in GB/s (median of RUNS); None when it cannot run.

    Needs torch with CUDA and triton (extra `gpu`); the buffers are far larger
    than the L2 cache, so the numbers come from VRAM and no flush is needed.
    """
    try:
        torch = importer("torch")
        if not torch.cuda.is_available():
            return None
        kernels = importer("app.lab.hardware.triton_kernels")
        n = BENCH_BUFFER_BYTES // FLOAT_BYTES
        a, b, c = (torch.empty(n, dtype=torch.float32, device="cuda") for _ in range(3))
        copy_ms = _median_ms(torch, lambda: kernels.copy(b, a))
        triad_ms = _median_ms(torch, lambda: kernels.triad(a, b, c, 3.0))
    except Exception:  # noqa: BLE001  # missing library, no compiler or driver trouble: no value
        return None
    best = max(
        gbs(2 * BENCH_BUFFER_BYTES, copy_ms) if copy_ms > 0 else 0.0,
        gbs(3 * BENCH_BUFFER_BYTES, triad_ms) if triad_ms > 0 else 0.0,
    )
    return best or None
