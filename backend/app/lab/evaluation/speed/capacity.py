"""Capacity scan: throughput at rising concurrency, measured on the client."""

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from app.core.errors import DomainError
from app.lab.engines.contract import GenerationRequest, InferenceEngine
from app.lab.evaluation.speed.runner import engine_failed, measure_guarded, throughput
from app.lab.evaluation.speed.stats import percentiles
from app.lab.evaluation.speed.timing import RequestTiming

# A level must beat the previous one by more than this to count as a gain.
MIN_GAIN = 0.10
SEQUENTIAL_NOTE = "the engine does not accept parallel requests"


@dataclass(frozen=True)
class LevelResult:
    concurrency: int
    throughput_tokens_per_s: float
    # None when every request of the level failed.
    ttft_p50: float | None
    errors: int


@dataclass(frozen=True)
class CapacityResult:
    levels: list[LevelResult]
    best_concurrency: int
    saturated: bool
    note: str | None = None


def engine_slots(engine: InferenceEngine) -> int:
    """Streams the engine serves at once; an engine that does not say serves one."""
    slots = getattr(engine, "max_concurrency", 1)
    return slots if type(slots) is int and slots > 0 else 1


def one_pass(
    engine: InferenceEngine,
    prompts: Sequence[str],
    max_tokens: int,
    clock: Callable[[], float],
    offset: int,
) -> tuple[list[RequestTiming], int]:
    """Every prompt once, starting at `offset`; failed requests are counted."""
    timings: list[RequestTiming] = []
    errors = 0
    for index in range(len(prompts)):
        prompt = prompts[(offset + index) % len(prompts)]
        try:
            timings.append(
                measure_guarded(engine, GenerationRequest(prompt, max_tokens), clock)
            )
        except DomainError:
            errors += 1
    return timings, errors


def _level(
    engine: InferenceEngine,
    prompts: Sequence[str],
    max_tokens: int,
    clock: Callable[[], float],
    concurrency: int,
) -> LevelResult:
    start = clock()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [
            pool.submit(one_pass, engine, prompts, max_tokens, clock, worker)
            for worker in range(concurrency)
        ]
        passes = [future.result() for future in futures]
    wall_s = clock() - start
    timings = [timing for done, _ in passes for timing in done]
    tokens = sum(timing.output_tokens for timing in timings)
    return LevelResult(
        concurrency=concurrency,
        throughput_tokens_per_s=throughput(tokens, wall_s),
        ttft_p50=percentiles([t.ttft_s for t in timings]).p50 if timings else None,
        errors=sum(errors for _, errors in passes),
    )


def capacity_scan(
    engine: InferenceEngine,
    prompts: Sequence[str],
    max_tokens: int,
    clock: Callable[[], float],
    levels: Sequence[int] = (1, 2, 4, 8, 16),
) -> CapacityResult:
    if not prompts:
        raise DomainError("metrics_invalid", "At least one prompt is needed.")
    slots = engine_slots(engine)
    planned = [1] if slots == 1 else [n for n in levels if 1 <= n <= slots]
    if not planned:
        raise DomainError("metrics_invalid", "No concurrency level to measure.")
    results: list[LevelResult] = []
    best: LevelResult | None = None
    saturated = False
    for concurrency in planned:
        level = _level(engine, prompts, max_tokens, clock, concurrency)
        results.append(level)
        if level.errors:
            break
        if best is not None and level.throughput_tokens_per_s < (
            best.throughput_tokens_per_s * (1 + MIN_GAIN)
        ):
            saturated = True
            break
        best = level
    if best is None:
        raise engine_failed()
    note = SEQUENTIAL_NOTE if slots == 1 else None
    return CapacityResult(results, best.concurrency, saturated, note)
