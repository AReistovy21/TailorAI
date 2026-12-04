"""API shape of the layer contribution analysis routes."""

from datetime import datetime
from uuid import UUID

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel


class LayerAnalysisCreate(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")

    artifact_id: UUID
    calibration_set_id: UUID
    max_tokens: int = Field(default=2048, ge=1, le=8192)


class LayerContribution(ApiModel):
    layer: int = Field(ge=0)
    contribution: float
    expert_frequency: list[float] | None = None


class LayerAnalysisRead(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(from_attributes=True)

    id: UUID
    artifact_id: UUID
    calibration_set_id: UUID
    tokens: int
    layers: list[LayerContribution]
    config_hash: str
    created_at: datetime


class LayerAnalysisList(ApiModel):
    items: list[LayerAnalysisRead]
    total: int
