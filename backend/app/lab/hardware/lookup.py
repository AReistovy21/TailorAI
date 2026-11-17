"""Static table of GPU peak memory bandwidth, keyed by the name `nvidia-smi` prints."""

import json
from collections.abc import Mapping
from pathlib import Path

GPU_BANDWIDTH_PATH: Path = Path(__file__).with_name("gpu_bandwidth.json")


def load_bandwidth_table(path: Path = GPU_BANDWIDTH_PATH) -> dict[str, float]:
    """GPU name to peak bandwidth in GB/s."""
    raw: dict[str, float] = json.loads(path.read_text(encoding="utf-8"))
    return raw


def lookup_bandwidth_gbs(gpu_name: str, table: Mapping[str, float]) -> float | None:
    """Exact name match, case-insensitive; no guess for an unknown GPU."""
    wanted = gpu_name.strip().lower()
    for name, gbs in table.items():
        if name.lower() == wanted:
            return gbs
    return None
