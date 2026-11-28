"""API shape of the quantization routes."""

from datetime import datetime
from uuid import UUID

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel
from app.lab.quantization.contract import Calibration, Output


class QuantizationCreate(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")

    source_model: str = Field(min_length=1, max_length=300)
    method: str = Field(min_length=1, max_length=50)
    format: str = Field(min_length=1, max_length=50)
    engine: str = Field(min_length=1, max_length=100)
    calibration_dataset: str | None = Field(default=None, max_length=300)
    gpu_arch: str | None = Field(default=None, pattern=r"^[0-9]+\.[0-9]+$")
    machine_id: UUID | None = None


class OptionsQuery(ApiModel):
    engine: str = Field(min_length=1, max_length=100)
    gpu_arch: str | None = Field(default=None, pattern=r"^[0-9]+\.[0-9]+$")
    machine_id: UUID | None = None


class QuantizationOption(ApiModel):
    method: str
    label: str
    output: Output
    format: str
    enabled: bool
    blocked_reason: str | None
    calibration: Calibration
    typical_seconds: int


class QuantizationOptionList(ApiModel):
    items: list[QuantizationOption]


class QuantizationRunRead(ApiModel):
    id: UUID
    job_id: UUID
    source_model: str
    method: str
    format: str
    engine: str
    calibration_dataset: str | None
    recipe_hash: str
    machine_id: UUID
    status: str
    error_code: str | None
    message: str | None
    created_at: datetime
    duration_seconds: int | None
    artifact_id: UUID | None


class QuantizationRunList(ApiModel):
    items: list[QuantizationRunRead]
    total: int
