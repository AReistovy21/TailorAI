"""API shape of model downloads."""

import uuid
from typing import Literal

from pydantic import ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.core.schemas import ApiModel


class ModelDownloadCreate(ApiModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True
    )

    model_id: str = Field(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", max_length=200)
    file_name: str = Field(min_length=1, max_length=300)
    machine_id: uuid.UUID | None = None


class ModelDownloadRead(ApiModel):
    id: uuid.UUID
    model_id: str
    file_name: str
    size_bytes: int | None
    sha256: str | None
    status: Literal["queued", "running", "succeeded", "failed", "cancelled"]


class ModelDownloadList(ApiModel):
    items: list[ModelDownloadRead]
    total: int
