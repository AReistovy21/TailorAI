"""API shape of the hardware inventory."""

from dataclasses import asdict
from typing import Self

from app.core.schemas import ApiModel
from app.lab.hardware.domain import BandwidthSourceName, Hardware


class GpuRead(ApiModel):
    name: str
    vram_total_mb: int
    vram_free_mb: int
    memory_bandwidth_gbs: float | None
    bandwidth_source: BandwidthSourceName | None


class HardwareRead(ApiModel):
    os: str
    os_version: str
    cpu_count: int
    ram_total_bytes: int
    disk_free_bytes: int
    gpus: list[GpuRead]

    @classmethod
    def from_domain(cls, hardware: Hardware) -> Self:
        return cls.model_validate(asdict(hardware))
