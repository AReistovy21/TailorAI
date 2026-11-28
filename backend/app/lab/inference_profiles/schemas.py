"""API shape of inference profiles."""

from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import ConfigDict, Field, StringConstraints, model_validator

from app.core.schemas import ApiModel

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class _Options(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")

    kv_cache_type: str | None = Field(default=None, max_length=50)
    cuda_graphs: bool = False
    context_size: int | None = Field(default=None, ge=1, le=1_048_576)
    temperature: float | None = Field(default=None, ge=0, le=2)
    top_p: float | None = Field(default=None, ge=0, le=1)
    top_k: int | None = Field(default=None, ge=0, le=1000)


class InferenceProfileCreate(_Options):
    name: Name
    engine: str = Field(min_length=1, max_length=100)


class InferenceProfileUpdate(_Options):
    """Every field optional; read it with `model_dump(exclude_unset=True)`."""

    name: Name | None = None
    engine: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def _something_to_change(self) -> Self:
        sent = self.model_fields_set
        if not sent:
            raise ValueError("Send at least one field.")
        required = sent & {"name", "engine", "cuda_graphs"}
        if any(getattr(self, field) is None for field in required):
            raise ValueError("name, engine and cudaGraphs cannot be null.")
        return self


class InferenceProfileRead(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(from_attributes=True)

    id: UUID
    name: str
    engine: str
    kv_cache_type: str | None
    cuda_graphs: bool
    context_size: int | None
    temperature: float | None
    top_p: float | None
    top_k: int | None
    created_at: datetime
    updated_at: datetime


class InferenceProfileList(ApiModel):
    items: list[InferenceProfileRead]
    total: int
