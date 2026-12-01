"""GPU telemetry sampled in a background thread while a run executes."""

import threading
from dataclasses import dataclass
from types import TracebackType
from typing import Self

from app.lab.hardware.domain import GpuSample
from app.lab.hardware.probe import TelemetryReader


@dataclass(frozen=True)
class TelemetrySummary:
    samples: int
    peak_memory_used_mb: int | None
    peak_utilization_pct: int | None
    peak_temperature_c: int | None
    peak_power_w: float | None


def summarize(samples: list[GpuSample]) -> TelemetrySummary:
    """Peak of each value over every sample (all GPUs); None when nothing was read."""
    powers = [s.power_w for s in samples if s.power_w is not None]
    return TelemetrySummary(
        samples=len(samples),
        peak_memory_used_mb=max((s.memory_used_mb for s in samples), default=None),
        peak_utilization_pct=max((s.utilization_pct for s in samples), default=None),
        peak_temperature_c=max((s.temperature_c for s in samples), default=None),
        peak_power_w=max(powers, default=None),
    )


class TelemetrySampler:
    """`with TelemetrySampler(reader, 1.0) as s:` samples until the block ends."""

    def __init__(self, reader: TelemetryReader, interval_s: float) -> None:
        if interval_s <= 0:
            raise ValueError("interval_s must be greater than 0")
        self._reader = reader
        self._interval_s = interval_s
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self.samples: list[GpuSample] = []
        self.errors = 0

    def __enter__(self) -> Self:
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._stop.set()
        self._thread.join()

    def summary(self) -> TelemetrySummary:
        return summarize(self.samples)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.samples.extend(self._reader.read())
            except Exception:  # a failed read must never stop the run
                self.errors += 1
            self._stop.wait(self._interval_s)
