"""API shape of a generation request."""

import uuid
from typing import Self

from pydantic import ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

from app.core.schemas import ApiModel


class GenerationCreate(ApiModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True
    )

    engine: str = Field(min_length=1, max_length=100)
    model_file: str | None = Field(default=None, min_length=1, max_length=400)
    model_name: str | None = Field(default=None, min_length=1, max_length=200)
    prompt: str = Field(min_length=1, max_length=8000)
    max_tokens: int = Field(default=256, ge=1, le=2048)
    context: int = Field(default=4096, ge=256, le=131072)
    machine_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _exactly_one_model(self) -> Self:
        if (self.model_file is None) == (self.model_name is None):
            raise ValueError("give exactly one of modelFile and modelName")
        return self
