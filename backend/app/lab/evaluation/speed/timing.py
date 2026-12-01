"""Time to first token and time per output token of one streamed request."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from app.core.errors import DomainError
from app.lab.engines.contract import GenerationRequest, InferenceEngine


@dataclass(frozen=True)
class RequestTiming:
    ttft_s: float
    # None with a single token: there is no gap between tokens to measure.
    tpot_s: float | None
    output_tokens: int
    total_s: float


def timing_from_events(start: float, token_times: Sequence[float]) -> RequestTiming:
    if not token_times:
        raise DomainError("engine_no_tokens", "The engine produced no token.")
    times = [start, *token_times]
    if any(later < earlier for earlier, later in zip(times, times[1:], strict=False)):
        raise DomainError("metrics_invalid", "The clock went backwards.")
    count = len(token_times)
    tpot = (token_times[-1] - token_times[0]) / (count - 1) if count > 1 else None
    return RequestTiming(
        ttft_s=token_times[0] - start,
        tpot_s=tpot,
        output_tokens=count,
        total_s=token_times[-1] - start,
    )


def measure_request(
    engine: InferenceEngine, request: GenerationRequest, clock: Callable[[], float]
) -> RequestTiming:
    """Stream one request to the end, closing the stream also on error."""
    token_times: list[float] = []
    start = clock()
    stream = engine.stream(request)
    try:
        for _ in stream:
            token_times.append(clock())
    finally:
        stream.close()
    return timing_from_events(start, token_times)
