"""API shape of the training routes."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel


class TrainingGateQuery(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="ignore")

    method: Literal["qlora", "lora16"]
    machine_id: str | None = None


class TrainingGateRead(ApiModel):
    method: str
    allowed: bool
    required_vram_gb: float
    free_vram_gb: float | None
    reason: str | None


class DatasetForm(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="ignore")

    name: str | None = Field(default=None, max_length=100)


class TrainingDatasetRead(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(from_attributes=True)

    id: UUID
    name: str
    format: str
    rows: int
    size_bytes: int
    sha256: str
    created_at: datetime


class TrainingDatasetList(ApiModel):
    items: list[TrainingDatasetRead]
    total: int
