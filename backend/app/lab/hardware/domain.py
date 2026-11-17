"""What the profiler knows about the machine; the API shape lives in schemas.py."""

from dataclasses import dataclass
from typing import Literal

BandwidthSourceName = Literal["measured", "benchmark", "lookup"]


@dataclass(frozen=True)
class Gpu:
    name: str
    vram_total_mb: int
    vram_free_mb: int
    # Peak memory bandwidth; None until a source can provide it.
    memory_bandwidth_gbs: float | None = None
    bandwidth_source: BandwidthSourceName | None = None


@dataclass(frozen=True)
class Hardware:
    os: str
    os_version: str
    cpu_count: int
    ram_total_bytes: int
    disk_free_bytes: int
    # Empty when there is no NVIDIA GPU or its driver is missing (CPU-only).
    gpus: list[Gpu]
