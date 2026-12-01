"""A sequential speed run: TTFT, TPOT and throughput over the user's prompts."""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from app.core.errors import DomainError
from app.lab.engines.contract import GenerationRequest, InferenceEngine
from app.lab.evaluation.speed.stats import Percentiles, percentiles
from app.lab.evaluation.speed.timing import RequestTiming, measure_request

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SpeedReport:
    requests: int
    output_tokens: int
    wall_s: float
    throughput_tokens_per_s: float
    ttft: Percentiles
    # None when every answer had a single token.
    tpot: Percentiles | None


def engine_failed() -> DomainError:
    return DomainError("engine_failed", "The engine failed.")


def measure_guarded(
    engine: InferenceEngine, request: GenerationRequest, clock: Callable[[], float]
) -> RequestTiming:
    """`measure_request`, with any engine exception logged and made clean."""
    try:
        return measure_request(engine, request, clock)
    except DomainError:
        raise
    except Exception as exc:
        # The traceback may hold host paths: it goes to the log, never the message.
        logger.exception("speed run: the engine failed")
        raise engine_failed() from exc


def throughput(tokens: int, wall_s: float) -> float:
    return tokens / wall_s if wall_s > 0 else 0.0


def run_speed(
    engine: InferenceEngine,
    prompts: Sequence[str],
    max_tokens: int,
    clock: Callable[[], float],
) -> SpeedReport:
    if not prompts:
        raise DomainError("metrics_invalid", "At least one prompt is needed.")
    start = clock()
    timings = [
        measure_guarded(engine, GenerationRequest(prompt, max_tokens), clock)
        for prompt in prompts
    ]
    wall_s = clock() - start
    tokens = sum(t.output_tokens for t in timings)
    tpots = [t.tpot_s for t in timings if t.tpot_s is not None]
    return SpeedReport(
        requests=len(timings),
        output_tokens=tokens,
        wall_s=wall_s,
        throughput_tokens_per_s=throughput(tokens, wall_s),
        ttft=percentiles([t.ttft_s for t in timings]),
        tpot=percentiles(tpots) if tpots else None,
    )
