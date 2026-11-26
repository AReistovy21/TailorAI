"""API shape of the quantization routes."""

from uuid import UUID

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel
from app.lab.quantization.contract import Calibration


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
    format: str
    enabled: bool
    blocked_reason: str | None
    calibration: Calibration
    typical_seconds: int


class QuantizationOptionList(ApiModel):
    items: list[QuantizationOption]
