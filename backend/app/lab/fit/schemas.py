"""API shape of the fit estimate."""

from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator

from app.core.schemas import ApiModel
from app.lab.fit.estimate import FitEstimate, FitOptions

KV_BITS = (4, 8, 16, 32)


class FitQuery(ApiModel):
    model_id: str = Field(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", max_length=200)
    weight_file: str | None = Field(default=None, max_length=300)
    context: int = Field(default=4096, ge=1, le=10_000_000)
    kv_bits: int = 16
    machine_id: UUID | None = None

    @field_validator("kv_bits")
    @classmethod
    def _kv_bits_allowed(cls, value: int) -> int:
        # A Literal would not coerce the query-string "8" into 8.
        if value not in KV_BITS:
            raise ValueError(f"must be one of {KV_BITS}")
        return value


class FitEstimateRead(ApiModel):
    verdict: Literal["all_gpu", "hybrid", "too_big", "unknown"]
    estimated: Literal[True]
    weight_bytes: int | None
    kv_cache_bytes: int | None
    overhead_bytes: int
    required_bytes: int | None
    gpu_layers: int
    total_layers: int
    tokens_per_second: float | None
    disk_ok: bool | None
    context: int
    kv_bits: int
    reason: str | None

    @classmethod
    def from_domain(cls, result: FitEstimate, options: FitOptions) -> Self:
        return cls.model_validate(
            result.__dict__
            | {
                "verdict": result.verdict.value,
                "context": options.context,
                "kv_bits": options.kv_bits,
            }
        )
