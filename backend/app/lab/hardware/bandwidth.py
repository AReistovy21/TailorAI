"""GPU memory bandwidth: benchmark, static lookup, and calibration from real runs.

Cascade, strongest evidence first: measured (a real inference) > benchmark > lookup.
"""

import json
from collections.abc import Callable, Mapping
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Literal

BandwidthSource = Literal["measured", "benchmark", "lookup"]
GPU_BANDWIDTH_PATH: Path = Path(__file__).with_name("gpu_bandwidth.json")
BENCH_BUFFER_BYTES: int = 256 * 1024**2
BENCH_COPIES: int = 50  # about 100 ms on a 300 GB/s card
BYTES_PER_GB: float = 1e9
# Share of the peak bandwidth that decoding really reaches (roofline in ROADMAP P1).
BANDWIDTH_EFFICIENCY: float = 0.80

Importer = Callable[[str], ModuleType]


def load_bandwidth_table(path: Path = GPU_BANDWIDTH_PATH) -> dict[str, float]:
    """GPU name (as `nvidia-smi` prints it) to peak bandwidth in GB/s."""
    raw: dict[str, float] = json.loads(path.read_text(encoding="utf-8"))
    return raw


def lookup_bandwidth_gbs(gpu_name: str, table: Mapping[str, float]) -> float | None:
    """Exact name match, case-insensitive; no guess for an unknown GPU."""
    wanted = gpu_name.strip().lower()
    for name, gbs in table.items():
        if name.lower() == wanted:
            return gbs
    return None


def benchmark_bandwidth_gbs(importer: Importer = import_module) -> float | None:
    """Time device-to-device copies with PyTorch; None when it cannot run.

    PyTorch is never installed by this app: without it (or without CUDA) the
    lookup and the calibration take over.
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


def bandwidth_from_throughput(tokens_per_s: float, model_bytes: int) -> float:
    """Peak bandwidth implied by a real run: each token reads the weights once."""
    return tokens_per_s * model_bytes / BYTES_PER_GB / BANDWIDTH_EFFICIENCY


def refine(previous: float | None, measured: float) -> float:
    """Average a new measurement with the stored one."""
    # shortcut: plain mean of the last two; use a weighted history if runs vary a lot.
    return measured if previous is None else (previous + measured) / 2


def resolve_bandwidth(
    gpu_name: str,
    *,
    measured: float | None,
    benchmark: Callable[[], float | None],
    table: Mapping[str, float],
) -> tuple[float | None, BandwidthSource | None]:
    """The strongest available bandwidth for this GPU and where it came from."""
    if measured is not None:
        return measured, "measured"
    if (gbs := benchmark()) is not None:
        return gbs, "benchmark"
    if (gbs := lookup_bandwidth_gbs(gpu_name, table)) is not None:
        return gbs, "lookup"
    return None, None
