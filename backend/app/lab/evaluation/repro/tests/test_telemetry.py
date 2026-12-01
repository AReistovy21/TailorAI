"""P3.4: GPU telemetry sampled in a thread that never blocks the run."""

import time

import pytest

from app.lab.evaluation.repro.telemetry import (
    TelemetrySampler,
    TelemetrySummary,
    summarize,
)
from app.lab.hardware.domain import GpuSample


def sample(mem: int, util: int, temp: int, power: float | None) -> GpuSample:
    return GpuSample(
        memory_used_mb=mem, utilization_pct=util, temperature_c=temp, power_w=power
    )


def test_summarize_takes_the_peak_of_each_value() -> None:
    summary = summarize(
        [
            sample(1000, 10, 50, 30.0),
            sample(3000, 90, 70, 80.5),
            sample(2000, 40, 60, 55.0),
        ]
    )
    assert summary == TelemetrySummary(
        samples=3,
        peak_memory_used_mb=3000,
        peak_utilization_pct=90,
        peak_temperature_c=70,
        peak_power_w=80.5,
    )


def test_summarize_ignores_a_power_the_card_does_not_report() -> None:
    summary = summarize([sample(1, 1, 1, None), sample(2, 2, 2, 12.0)])
    assert summary.peak_power_w == 12.0
    assert summarize([sample(1, 1, 1, None)]).peak_power_w is None


def test_summarize_given_no_samples_has_no_peaks() -> None:
    assert summarize([]) == TelemetrySummary(0, None, None, None, None)


class Reader:
    """Answers one sample per call, counting the calls."""

    def __init__(self, fail_first: int = 0, empty: bool = False) -> None:
        self.calls = 0
        self._fail_first = fail_first
        self._empty = empty

    def read(self) -> list[GpuSample]:
        self.calls += 1
        if self.calls <= self._fail_first:
            raise OSError("nvidia-smi went away")
        return [] if self._empty else [sample(self.calls, 5, 40, 10.0)]


def test_sampler_collects_samples_while_the_block_runs() -> None:
    reader = Reader()
    with TelemetrySampler(reader, interval_s=0.01) as sampler:
        time.sleep(0.2)
    assert len(sampler.samples) >= 3
    assert sampler.summary().samples == len(sampler.samples)


def test_sampler_stops_without_blocking_the_caller() -> None:
    started = time.monotonic()
    with TelemetrySampler(Reader(), interval_s=0.01):
        pass
    assert time.monotonic() - started < 1.0


def test_sampler_given_a_reader_that_fails_keeps_running_and_counts_errors() -> None:
    reader = Reader(fail_first=2)
    with TelemetrySampler(reader, interval_s=0.01) as sampler:
        time.sleep(0.2)
    assert sampler.errors == 2
    assert len(sampler.samples) >= 1  # it recovered after the failures


def test_sampler_given_no_gpu_has_no_samples_and_no_errors() -> None:
    with TelemetrySampler(Reader(empty=True), interval_s=0.01) as sampler:
        time.sleep(0.1)
    assert sampler.samples == [] and sampler.errors == 0


def test_sampler_given_an_exception_in_the_block_still_stops_the_thread() -> None:
    sampler = TelemetrySampler(Reader(), interval_s=0.01)
    with pytest.raises(RuntimeError):
        with sampler:
            raise RuntimeError("the run failed")
    count = len(sampler.samples)
    time.sleep(0.1)
    assert len(sampler.samples) == count  # no more samples after the block ended


def test_sampler_given_a_zero_interval_raises() -> None:
    with pytest.raises(ValueError):
        TelemetrySampler(Reader(), interval_s=0)
