"""Builds the hardware profile: the machine's components plus GPU bandwidth."""

from collections.abc import Callable, Mapping
from dataclasses import replace

from app.lab.hardware.calibration import bandwidth_from_throughput, refine
from app.lab.hardware.domain import Gpu, Hardware
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.sources import (
    BandwidthSource,
    BenchmarkSource,
    LookupSource,
    MeasuredSource,
    resolve_bandwidth,
)
from app.lab.hardware.store import ProfileStore

Benchmark = Callable[[], float | None]


def build_profile(
    probe: HardwareProbe,
    store: ProfileStore,
    table: Mapping[str, float],
    benchmark: Benchmark,
    previous: Hardware | None = None,
) -> Hardware:
    """Read the machine and give every GPU its strongest bandwidth source."""
    hardware = probe.read()
    benchmarked = {
        gpu.name: gpu.memory_bandwidth_gbs
        for gpu in (previous.gpus if previous else [])
        if gpu.bandwidth_source == "benchmark"
    }
    sources: list[BandwidthSource] = [
        MeasuredSource(store.read_calibration()),
        BenchmarkSource(benchmark, known=benchmarked),
        LookupSource(table),
    ]
    return replace(hardware, gpus=[_with_bandwidth(g, sources) for g in hardware.gpus])


def _with_bandwidth(gpu: Gpu, sources: list[BandwidthSource]) -> Gpu:
    gbs, source = resolve_bandwidth(gpu.name, sources)
    return replace(gpu, memory_bandwidth_gbs=gbs, bandwidth_source=source)


def record_measurement(
    store: ProfileStore, gpu_name: str, tokens_per_s: float, model_bytes: int
) -> float:
    """Refine the GPU's bandwidth from a real inference; returns the stored value."""
    calibration = store.read_calibration()
    gbs = refine(
        calibration.get(gpu_name), bandwidth_from_throughput(tokens_per_s, model_bytes)
    )
    store.write_calibration({**calibration, gpu_name: gbs})
    return gbs
