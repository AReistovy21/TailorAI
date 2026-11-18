"""API shape of the first-start filter."""

from typing import Self
from uuid import UUID

from pydantic import Field, field_validator

from app.core.schemas import ApiModel
from app.lab.catalog.schemas import CatalogModelRead, FamilyId
from app.lab.first_start.service import FirstStartPage
from app.lab.fit.estimate import FitOptions
from app.lab.fit.schemas import KV_BITS, FitEstimateRead


class FirstStartQuery(ApiModel):
    family: FamilyId
    context: int = Field(default=4096, ge=1, le=10_000_000)
    kv_bits: int = 16
    machine_id: UUID | None = None
    limit: int = Field(default=10, ge=1, le=20)
    offset: int = Field(default=0, ge=0, le=100)

    @field_validator("kv_bits")
    @classmethod
    def _kv_bits_allowed(cls, value: int) -> int:
        if value not in KV_BITS:
            raise ValueError(f"must be one of {KV_BITS}")
        return value


class FirstStartModelRead(CatalogModelRead):
    weight_file: str | None
    fit: FitEstimateRead


class FirstStartList(ApiModel):
    items: list[FirstStartModelRead]
    total: int
    scanned: int
    skipped: int

    @classmethod
    def from_domain(cls, page: FirstStartPage, options: FitOptions) -> Self:
        items = [
            FirstStartModelRead.model_validate(
                m.model.__dict__
                | {
                    "weight_file": m.weight_file,
                    "fit": FitEstimateRead.from_domain(m.fit, options),
                }
            )
            for m in page.items
        ]
        return cls(
            items=items, total=len(items), scanned=page.scanned, skipped=page.skipped
        )
