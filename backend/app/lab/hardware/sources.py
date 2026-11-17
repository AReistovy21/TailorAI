"""Where a GPU's memory bandwidth can come from, strongest evidence first.

A new source is a new class that follows `BandwidthSource`, added to the list
that `build_profile` passes to `resolve_bandwidth`; the resolver never changes.
"""

from collections.abc import Callable, Mapping, Sequence
from typing import Protocol

from app.lab.hardware.domain import BandwidthSourceName
from app.lab.hardware.lookup import lookup_bandwidth_gbs


class BandwidthSource(Protocol):
    @property
    def name(self) -> BandwidthSourceName: ...

    def bandwidth_gbs(self, gpu_name: str) -> float | None:
        """The bandwidth in GB/s for this GPU, or None when this source cannot say."""
        ...


class MeasuredSource:
    """Values refined from real inference runs."""

    name: BandwidthSourceName = "measured"

    def __init__(self, calibration: Mapping[str, float]) -> None:
        self._calibration = calibration

    def bandwidth_gbs(self, gpu_name: str) -> float | None:
        return self._calibration.get(gpu_name)


class BenchmarkSource:
    """A micro-benchmark, run once: a value known for the same GPU is reused."""

    name: BandwidthSourceName = "benchmark"

    def __init__(
        self,
        benchmark: Callable[[], float | None],
        known: Mapping[str, float | None] | None = None,
    ) -> None:
        self._benchmark = benchmark
        self._known = known or {}

    def bandwidth_gbs(self, gpu_name: str) -> float | None:
        return self._known.get(gpu_name) or self._benchmark()


class LookupSource:
    """The static table, by GPU name."""

    name: BandwidthSourceName = "lookup"

    def __init__(self, table: Mapping[str, float]) -> None:
        self._table = table

    def bandwidth_gbs(self, gpu_name: str) -> float | None:
        return lookup_bandwidth_gbs(gpu_name, self._table)


def resolve_bandwidth(
    gpu_name: str, sources: Sequence[BandwidthSource]
) -> tuple[float | None, BandwidthSourceName | None]:
    """The first answer in `sources` order and which source gave it."""
    for source in sources:
        gbs = source.bandwidth_gbs(gpu_name)
        if gbs is not None:
            return gbs, source.name
    return None, None
