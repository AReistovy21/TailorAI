"""Hardware inventory of the machine the app runs on."""

from app.core.schemas import ApiModel


class GpuRead(ApiModel):
    name: str
    vram_total_mb: int
    vram_free_mb: int


class HardwareRead(ApiModel):
    os: str
    os_version: str
    cpu_count: int
    ram_total_bytes: int
    disk_free_bytes: int
    # Empty when there is no NVIDIA GPU or its driver is missing (CPU-only).
    gpus: list[GpuRead]
