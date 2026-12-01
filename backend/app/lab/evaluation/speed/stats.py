"""Percentiles of a list of measurements (linear interpolation)."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.core.errors import DomainError


@dataclass(frozen=True)
class Percentiles:
    p50: float
    p90: float
    p95: float
    p99: float


def _at(ordered: list[float], p: float) -> float:
    index = p / 100 * (len(ordered) - 1)
    low = int(index)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (index - low)


def percentiles(values: Sequence[float]) -> Percentiles:
    if not values:
        raise DomainError("metrics_invalid", "No measurement to summarise.")
    ordered = sorted(values)
    return Percentiles(*(_at(ordered, p) for p in (50, 90, 95, 99)))
