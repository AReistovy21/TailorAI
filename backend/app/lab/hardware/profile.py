"""Builds the hardware profile: the machine's components plus GPU bandwidth."""

from collections.abc import Callable, Mapping

from app.lab.hardware.bandwidth import (
    bandwidth_from_throughput,
    refine,
    resolve_bandwidth,
)
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.schemas import GpuRead, HardwareRead
from app.lab.hardware.store import ProfileStore

Benchmark = Callable[[], float | None]


def build_profile(
    probe: HardwareProbe,
    store: ProfileStore,
    table: Mapping[str, float],
    benchmark: Benchmark,
    previous: HardwareRead | None = None,
) -> HardwareRead:
    """Read the machine and give every GPU its strongest bandwidth source."""
    hardware = probe.read()
    calibration = store.read_calibration()
    known = {
        gpu.name: gpu.memory_bandwidth_gbs
        for gpu in (previous.gpus if previous else [])
        if gpu.bandwidth_source == "benchmark"
    }

    def cached_benchmark(name: str) -> Benchmark:
        # A benchmark is a one-off at first start: reuse it while the GPU is the same.
        return lambda: known.get(name) or benchmark()

    gpus: list[GpuRead] = []
    for gpu in hardware.gpus:
        gbs, source = resolve_bandwidth(
            gpu.name,
            measured=calibration.get(gpu.name),
            benchmark=cached_benchmark(gpu.name),
            table=table,
        )
        gpus.append(
            gpu.model_copy(
                update={"memory_bandwidth_gbs": gbs, "bandwidth_source": source}
            )
        )
    return hardware.model_copy(update={"gpus": gpus})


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
