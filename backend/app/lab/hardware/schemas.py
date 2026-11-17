"""Hardware inventory of the machine the app runs on."""

from app.core.schemas import ApiModel
from app.lab.hardware.bandwidth import BandwidthSource


class GpuRead(ApiModel):
    name: str
    vram_total_mb: int
    vram_free_mb: int
    # Peak memory bandwidth; None until a source can provide it.
    memory_bandwidth_gbs: float | None = None
    bandwidth_source: BandwidthSource | None = None


class HardwareRead(ApiModel):
    os: str
    os_version: str
    cpu_count: int
    ram_total_bytes: int
    disk_free_bytes: int
    # Empty when there is no NVIDIA GPU or its driver is missing (CPU-only).
    gpus: list[GpuRead]
