"""Values the cloud price connector hands to the Snapshot Synchronization Job."""

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class RawOffer:
    """One rentable offer as a cloud provider names it."""

    provider: str
    cloud_gpu_name: str
    gpu_count: int
    hourly_price: Decimal
    # 0..1; None when the provider publishes no reliability score.
    reliability: float | None


@dataclass(frozen=True)
class GpuPrice:
    """Median hourly price of one catalog GPU in one count, over verified offers."""

    gpu_id: str
    gpu_count: int
    median_hourly_price: Decimal
    offers_used: int


@dataclass(frozen=True)
class SourceFailure:
    """One provider that could not be read; the others still proceed."""

    provider: str
    message: str


@dataclass(frozen=True)
class PriceResult:
    prices: list[GpuPrice] = field(default_factory=list)
    failures: list[SourceFailure] = field(default_factory=list)
