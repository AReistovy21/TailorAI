"""API shape of the training routes."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel
from app.lab.machines.colab.train.spec import Accelerator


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


type TrainingMethod = Literal["qlora", "lora16"]
type TrainingStatus = Literal["queued", "running", "succeeded", "failed", "cancelled"]


class TrainingParams(ApiModel):
    method: TrainingMethod
    rank: int = Field(default=16, ge=4, le=128)
    alpha: int = Field(default=32, ge=1, le=512)
    learning_rate: float = Field(default=0.0002, gt=0, le=1)
    epochs: int = Field(default=1, ge=1, le=10)
    batch_size: int = Field(default=4, ge=1, le=64)
    max_seq_length: int = Field(default=1024, ge=128, le=8192)
    max_steps: int | None = Field(default=None, ge=1, le=100000)
    seed: int = Field(default=42, ge=0, le=2147483647)


class TrainingCreate(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")

    base_model: str = Field(max_length=300)
    dataset_id: UUID
    machine_id: UUID | None = None
    accelerator: Accelerator | None = None  # Colab only; None = Colab's default
    method: TrainingMethod
    rank: int = Field(default=16, ge=4, le=128)
    alpha: int = Field(default=32, ge=1, le=512)
    learning_rate: float = Field(default=0.0002, gt=0, le=1)
    epochs: int = Field(default=1, ge=1, le=10)
    batch_size: int = Field(default=4, ge=1, le=64)
    max_seq_length: int = Field(default=1024, ge=128, le=8192)
    max_steps: int | None = Field(default=None, ge=1, le=100000)
    seed: int = Field(default=42, ge=0, le=2147483647)


class TrainingRunRead(ApiModel):
    id: UUID
    job_id: UUID
    base_model: str
    dataset_id: UUID
    machine_id: UUID
    params: TrainingParams
    status: TrainingStatus
    error_code: str | None
    message: str | None
    created_at: datetime
    duration_seconds: int | None
    final_loss: float | None
    adapter_artifact_id: UUID | None


class TrainingRunList(ApiModel):
    items: list[TrainingRunRead]
    total: int
