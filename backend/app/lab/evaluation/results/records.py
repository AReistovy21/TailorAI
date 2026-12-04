"""A result is a measure record: one KPI value of one (model, quantization, dataset)."""

import math
import re
from dataclasses import dataclass
from datetime import UTC, datetime

from app.core.errors import DomainError

_KPI_ID = re.compile(r"[a-z][a-z0-9_]*")
_HASH = re.compile(r"[0-9a-f]{64}")


def _invalid(message: str) -> DomainError:
    return DomainError("record_invalid", message)


@dataclass(frozen=True)
class MeasureRecord:
    kpi_id: str
    value: float
    unit: str
    ci_low: float | None
    ci_high: float | None
    n: int
    source: str
    config_hash: str
    env_hash: str
    catalog_hash: str
    recorded_at: datetime
    model_id: str
    quantization: str
    dataset: str
    artifact_sha256: str | None = None  # None: written before it was recorded
    dataset_revision: str | None = None  # "unpinned" when lm-eval gave none

    def __post_init__(self) -> None:
        if not _KPI_ID.fullmatch(self.kpi_id):
            raise _invalid("The kpi id must be snake_case.")
        if not math.isfinite(self.value):
            raise _invalid("The value must be a finite number.")
        if self.n < 0:
            raise _invalid("The sample size cannot be negative.")
        self._check_interval()
        for name in ("config_hash", "env_hash", "catalog_hash"):
            if not _HASH.fullmatch(getattr(self, name)):
                raise _invalid(f"The {name} must be 64 lower-case hex characters.")
        if self.artifact_sha256 is not None and not _HASH.fullmatch(
            self.artifact_sha256
        ):
            raise _invalid("The artifact_sha256 must be 64 lower-case hex characters.")
        if self.recorded_at.utcoffset() is None:
            raise _invalid("The time must carry its time zone.")
        object.__setattr__(self, "recorded_at", self.recorded_at.astimezone(UTC))
        for name in ("unit", "source", "model_id", "quantization", "dataset"):
            if not getattr(self, name):
                raise _invalid(f"The {name} cannot be empty.")

    def _check_interval(self) -> None:
        if self.ci_low is None and self.ci_high is None:
            return
        if self.ci_low is None or self.ci_high is None:
            raise _invalid("The confidence interval needs both bounds or none.")
        if not self.ci_low <= self.value <= self.ci_high:
            raise _invalid("The value must lie inside its confidence interval.")
