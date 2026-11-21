"""API shape of model downloads."""

import uuid
from typing import Literal, Self

from pydantic import ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

from app.core.schemas import ApiModel


class ModelDownloadCreate(ApiModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True
    )

    model_id: str = Field(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", max_length=200)
    kind: Literal["file", "folder"] = "file"
    file_name: str | None = Field(default=None, min_length=1, max_length=300)
    machine_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _file_name_matches_kind(self) -> Self:
        if (self.kind == "file") != (self.file_name is not None):
            raise ValueError("a file download needs fileName, a folder download none")
        return self


class ModelDownloadRead(ApiModel):
    id: uuid.UUID
    model_id: str
    file_name: str
    kind: Literal["file", "folder"]
    size_bytes: int | None
    sha256: str | None
    status: Literal["queued", "running", "succeeded", "failed", "cancelled"]


class ModelDownloadList(ApiModel):
    items: list[ModelDownloadRead]
    total: int
