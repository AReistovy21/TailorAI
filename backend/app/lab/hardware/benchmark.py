"""GPU memory bandwidth measured with a short PyTorch copy benchmark."""

from collections.abc import Callable
from importlib import import_module
from types import ModuleType

from app.lab.hardware.calibration import BYTES_PER_GB

BENCH_BUFFER_BYTES: int = 256 * 1024**2
BENCH_COPIES: int = 50  # about 100 ms on a 300 GB/s card

Importer = Callable[[str], ModuleType]


def benchmark_bandwidth_gbs(importer: Importer = import_module) -> float | None:
    """Time device-to-device copies with PyTorch; None when it cannot run.

    PyTorch is never installed by this app: without it (or without CUDA) the
    other bandwidth sources take over.
    """
    try:
        torch = importer("torch")
        if not torch.cuda.is_available():
            return None
        source = torch.empty(BENCH_BUFFER_BYTES, dtype=torch.uint8, device="cuda")
        target = torch.empty_like(source)
        target.copy_(source)  # warm-up
        torch.cuda.synchronize()
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)
        start.record()
        for _ in range(BENCH_COPIES):
            target.copy_(source)
        end.record()
        torch.cuda.synchronize()
        seconds = float(start.elapsed_time(end)) / 1000
    except (ImportError, RuntimeError):  # no torch, driver problem or out of memory
        return None
    if seconds <= 0:
        return None
    moved = 2 * BENCH_BUFFER_BYTES * BENCH_COPIES  # every copy reads and writes
    return moved / seconds / BYTES_PER_GB
