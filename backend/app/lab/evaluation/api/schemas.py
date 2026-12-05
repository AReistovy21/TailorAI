"""API shape of the evaluation routes."""

from typing import Literal
from uuid import UUID

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel


class EvaluationCreate(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")

    artifact_id: UUID
    benchmark: str = Field(min_length=1, max_length=100)
    limit: int | None = Field(default=None, ge=1)
    include_base: bool = False


Variant = Literal["artifact", "base"]


class CompareQuery(ApiModel):
    left_artifact_id: UUID
    right_artifact_id: UUID
    dataset: str = Field(min_length=1, max_length=100)
    left_variant: Variant = "artifact"
    right_variant: Variant = "artifact"


class KpiDeltaRead(ApiModel):
    kpi_id: str
    unit: str
    left: float
    right: float
    difference: float
    relative: float | None
    intervals_overlap: bool | None
    warnings: list[str]


class EvaluationComparison(ApiModel):
    deltas: list[KpiDeltaRead]
    only_left: list[str]
    only_right: list[str]
