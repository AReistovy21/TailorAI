"""Soak test: steady load for a while, throughput per time bucket, and its drift."""

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from app.core.errors import DomainError
from app.lab.engines.contract import GenerationRequest, InferenceEngine
from app.lab.evaluation.speed.capacity import engine_slots
from app.lab.evaluation.speed.runner import engine_failed, measure_guarded, throughput
from app.lab.evaluation.speed.stats import percentiles
from app.lab.evaluation.speed.timing import RequestTiming


@dataclass(frozen=True)
class Bucket:
    start_s: float
    requests: int
    output_tokens: int
    # Tokens over the span from the first start to the last end of its requests.
    throughput_tokens_per_s: float
    ttft_p50: float


@dataclass(frozen=True)
class SoakReport:
    buckets: list[Bucket]
    requests: int
    errors: int
    # Last bucket throughput over the first one, minus 1: negative = got slower.
    throughput_drift: float


# A finished request: seconds from the soak start to its own start, and its timing.
type _Sample = tuple[float, RequestTiming]


def _worker(
    engine: InferenceEngine,
    prompts: Sequence[str],
    max_tokens: int,
    clock: Callable[[], float],
    start: float,
    duration_s: float,
    offset: int,
) -> tuple[list[_Sample], int]:
    samples: list[_Sample] = []
    errors = 0
    index = offset
    while (begin := clock()) - start < duration_s:
        request = GenerationRequest(prompts[index % len(prompts)], max_tokens)
        index += 1
        try:
            samples.append((begin - start, measure_guarded(engine, request, clock)))
        except DomainError:
            errors += 1
    return samples, errors


def _bucket(start_s: float, samples: list[_Sample]) -> Bucket:
    tokens = sum(timing.output_tokens for _, timing in samples)
    first = min(begin for begin, _ in samples)
    last = max(begin + timing.total_s for begin, timing in samples)
    return Bucket(
        start_s=start_s,
        requests=len(samples),
        output_tokens=tokens,
        throughput_tokens_per_s=throughput(tokens, last - first),
        ttft_p50=percentiles([timing.ttft_s for _, timing in samples]).p50,
    )


def _buckets(samples: list[_Sample], bucket_s: float) -> list[Bucket]:
    grouped: dict[int, list[_Sample]] = {}
    for sample in samples:
        grouped.setdefault(int(sample[0] // bucket_s), []).append(sample)
    return [_bucket(key * bucket_s, grouped[key]) for key in sorted(grouped)]


def soak(
    engine: InferenceEngine,
    prompts: Sequence[str],
    max_tokens: int,
    duration_s: float,
    concurrency: int,
    clock: Callable[[], float],
    bucket_s: float,
) -> SoakReport:
    if duration_s <= 0 or bucket_s <= 0 or concurrency < 1 or not prompts:
        raise DomainError("metrics_invalid", "Invalid soak settings.")
    if concurrency > engine_slots(engine):
        raise DomainError(
            "metrics_invalid", "The engine does not serve that many requests at once."
        )
    start = clock()
    args = (engine, prompts, max_tokens, clock, start, duration_s)
    if concurrency == 1:
        runs = [_worker(*args, 0)]
    else:
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            futures = [pool.submit(_worker, *args, w) for w in range(concurrency)]
            runs = [future.result() for future in futures]
    samples = [sample for done, _ in runs for sample in done]
    errors = sum(errors for _, errors in runs)
    if not samples:
        raise engine_failed()
    buckets = _buckets(samples, bucket_s)
    first = buckets[0].throughput_tokens_per_s
    drift = buckets[-1].throughput_tokens_per_s / first - 1 if first > 0 else 0.0
    return SoakReport(buckets, len(samples), errors, drift)
