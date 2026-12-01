"""P3.3 part 2: capacity scan and soak test, measured on the client.

The capacity fakes cost real time (a few ms per token) because the scan runs threads;
the sequential soak uses the fake clock, so its buckets are worked out on paper.
"""

import threading
import time
from collections.abc import Generator

import pytest

from app.core.errors import DomainError
from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.evaluation.speed.capacity import CapacityResult, capacity_scan
from app.lab.evaluation.speed.soak import Bucket, SoakReport, soak

TOKEN_S = 0.01
PROMPTS = ["a", "b", "c"]


class SlotEngine:
    """Serves at most `slots` streams at once; each token costs TOKEN_S of real time."""

    def __init__(self, slots: int, max_concurrency: int) -> None:
        self._slots = threading.Semaphore(slots)
        self.max_concurrency = max_concurrency

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        with self._slots:
            for _ in range(request.max_tokens):
                time.sleep(TOKEN_S)
                yield TokenEvent("x")

    def close(self) -> None:
        pass


class SequentialEngine:
    """No `max_concurrency` attribute: treated as an engine that serves one stream."""

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        for _ in range(request.max_tokens):
            time.sleep(TOKEN_S / 10)
            yield TokenEvent("x")

    def close(self) -> None:
        pass


class SingleOnlyEngine:
    """Claims 4 slots but fails any stream that overlaps another one."""

    max_concurrency = 4

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active = 0

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        with self._lock:
            self._active += 1
            busy = self._active > 1
        try:
            if busy:
                raise RuntimeError("slot busy")
            for _ in range(request.max_tokens):
                time.sleep(TOKEN_S)
                yield TokenEvent("x")
        finally:
            with self._lock:
                self._active -= 1

    def close(self) -> None:
        pass


def test_capacity_scan_given_two_slots_finds_concurrency_two() -> None:
    engine = SlotEngine(slots=2, max_concurrency=8)
    result = capacity_scan(engine, PROMPTS, max_tokens=4, clock=time.perf_counter)
    assert isinstance(result, CapacityResult)
    assert result.best_concurrency == 2 and result.saturated
    # 1 -> 2 roughly doubles; 2 -> 4 gains nothing, so the scan stops at 4.
    assert [level.concurrency for level in result.levels] == [1, 2, 4]
    one, two, four = result.levels
    assert two.throughput_tokens_per_s > 1.5 * one.throughput_tokens_per_s
    assert four.throughput_tokens_per_s < 1.1 * two.throughput_tokens_per_s
    assert all(level.errors == 0 for level in result.levels)
    assert all(level.ttft_p50 is not None for level in result.levels)
    assert result.note is None


def test_capacity_scan_given_a_sequential_engine_runs_one_level_and_says_so() -> None:
    result = capacity_scan(
        SequentialEngine(), PROMPTS, max_tokens=2, clock=time.perf_counter
    )
    assert [level.concurrency for level in result.levels] == [1]
    assert result.best_concurrency == 1 and not result.saturated
    assert result.note == "the engine does not accept parallel requests"


def test_capacity_scan_caps_the_levels_at_the_engine_slots() -> None:
    engine = SlotEngine(slots=4, max_concurrency=2)
    result = capacity_scan(engine, PROMPTS, max_tokens=2, clock=time.perf_counter)
    assert [level.concurrency for level in result.levels] == [1, 2]


def test_capacity_scan_stops_at_the_first_level_with_errors() -> None:
    result = capacity_scan(
        SingleOnlyEngine(), PROMPTS, max_tokens=2, clock=time.perf_counter
    )
    assert [level.concurrency for level in result.levels] == [1, 2]
    assert result.levels[0].errors == 0 and result.levels[1].errors > 0
    assert result.best_concurrency == 1 and not result.saturated


def test_capacity_scan_given_no_prompts_raises() -> None:
    with pytest.raises(DomainError) as error:
        capacity_scan(SequentialEngine(), [], max_tokens=2, clock=time.perf_counter)
    assert error.value.code == "metrics_invalid"


# Soak test.


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class ScriptedEngine:
    """Request k uses scripts[k % len(scripts)]: the seconds before each token.

    A script of None advances the clock by `fail_s` and raises.
    """

    def __init__(
        self, clock: Clock, scripts: list[list[float] | None], fail_s: float = 0.25
    ) -> None:
        self._clock = clock
        self._scripts = scripts
        self._fail_s = fail_s
        self.calls = 0
        self.closed = 0

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        script = self._scripts[self.calls % len(self._scripts)]
        self.calls += 1
        try:
            if script is None:
                self._clock.now += self._fail_s
                raise RuntimeError("CUDA error at /secret/path")
            for delay in script:
                self._clock.now += delay
                yield TokenEvent("x")
        finally:
            self.closed += 1

    def close(self) -> None:
        pass


def test_soak_sequential_gives_the_hand_computed_buckets_and_drift() -> None:
    clock = Clock()
    # binary-exact delays, so bucket edges and the stop time are not off by 1e-16
    fast = [0.25, 0.125, 0.0625, 0.0625]  # 0.5 s, 4 tokens, ttft 0.25
    slow = [0.5, 0.25, 0.125, 0.125]  # 1.0 s, 4 tokens, ttft 0.5
    engine = ScriptedEngine(clock, [fast, fast, slow])
    # requests at 0.0-0.5 and 0.5-1.0 (bucket 0), 1.0-2.0 (bucket 1); at 2.0 it stops
    report = soak(
        engine,
        PROMPTS,
        max_tokens=4,
        duration_s=2.0,
        concurrency=1,
        clock=clock,
        bucket_s=1.0,
    )
    assert isinstance(report, SoakReport)
    assert report.requests == 3 and report.errors == 0
    assert report.buckets == [
        Bucket(
            start_s=0.0,
            requests=2,
            output_tokens=8,
            throughput_tokens_per_s=pytest.approx(8.0),  # type: ignore[arg-type]
            ttft_p50=pytest.approx(0.25),  # type: ignore[arg-type]
        ),
        Bucket(
            start_s=1.0,
            requests=1,
            output_tokens=4,
            throughput_tokens_per_s=pytest.approx(4.0),  # type: ignore[arg-type]
            ttft_p50=pytest.approx(0.5),  # type: ignore[arg-type]
        ),
    ]
    assert report.throughput_drift == pytest.approx(-0.5)  # 4 / 8 - 1
    assert engine.closed == 3


def test_soak_counts_a_failed_request_and_goes_on() -> None:
    clock = Clock()
    fast = [0.25, 0.125, 0.0625, 0.0625]
    # 0.0-0.5 ok, 0.5-0.75 fails, 0.75-1.25 ok, 1.25-1.5 fails, then stop at 1.5
    engine = ScriptedEngine(clock, [fast, None])
    report = soak(
        engine,
        PROMPTS,
        max_tokens=4,
        duration_s=1.5,
        concurrency=1,
        clock=clock,
        bucket_s=1.0,
    )
    assert report.requests == 2 and report.errors == 2
    assert [b.requests for b in report.buckets] == [2]
    assert report.throughput_drift == pytest.approx(0.0)  # one bucket


def test_soak_given_only_failures_raises_a_clean_error() -> None:
    clock = Clock()
    engine = ScriptedEngine(clock, [None])
    with pytest.raises(DomainError) as error:
        soak(
            engine,
            PROMPTS,
            max_tokens=4,
            duration_s=1.0,
            concurrency=1,
            clock=clock,
            bucket_s=0.5,
        )
    assert error.value.code == "engine_failed"
    assert "secret" not in error.value.message


@pytest.mark.parametrize(
    ("duration_s", "bucket_s", "concurrency"),
    [(0.0, 1.0, 1), (1.0, 0.0, 1), (1.0, 1.0, 0), (-1.0, 1.0, 1)],
)
def test_soak_given_invalid_settings_raises(
    duration_s: float, bucket_s: float, concurrency: int
) -> None:
    clock = Clock()
    with pytest.raises(DomainError) as error:
        soak(
            ScriptedEngine(clock, [[0.1]]),
            PROMPTS,
            max_tokens=1,
            duration_s=duration_s,
            concurrency=concurrency,
            clock=clock,
            bucket_s=bucket_s,
        )
    assert error.value.code == "metrics_invalid"


def test_soak_given_more_concurrency_than_the_engine_serves_raises() -> None:
    clock = Clock()
    with pytest.raises(DomainError) as error:
        soak(
            ScriptedEngine(clock, [[0.1]]),
            PROMPTS,
            max_tokens=1,
            duration_s=1.0,
            concurrency=2,
            clock=clock,
            bucket_s=0.5,
        )
    assert error.value.code == "metrics_invalid"


def test_soak_with_threads_fills_buckets_without_errors() -> None:
    engine = SlotEngine(slots=2, max_concurrency=2)
    report = soak(
        engine,
        PROMPTS,
        max_tokens=2,
        duration_s=0.3,
        concurrency=2,
        clock=time.perf_counter,
        bucket_s=0.1,
    )
    assert report.errors == 0 and report.requests >= 4
    assert report.buckets and all(b.requests > 0 for b in report.buckets)
    assert sum(b.requests for b in report.buckets) == report.requests
