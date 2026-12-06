"""API shape of harness projects."""

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import ConfigDict, Field, StringConstraints, model_validator

from app.core.schemas import ApiModel

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Area = Literal["work", "control"]


class _Strict(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")


class PluginRef(_Strict):
    plugin_id: str = Field(
        min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9._-]*$"
    )
    enabled: bool


class ProjectCreate(_Strict):
    name: Name
    inference_profile_id: UUID | None = None
    plugins: list[PluginRef] = Field(default_factory=list, max_length=50)


class ProjectUpdate(_Strict):
    """Every field optional; read it with `model_dump(exclude_unset=True)`."""

    name: Name | None = None
    inference_profile_id: UUID | None = None
    plugins: list[PluginRef] | None = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def _not_null(self) -> Self:
        for field in ("name", "plugins"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")
        return self


class ProjectRead(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(from_attributes=True)

    id: UUID
    name: str
    inference_profile_id: UUID | None
    plugins: list[PluginRef]
    status: Literal["idle", "running"] = "idle"
    created_at: datetime
    updated_at: datetime


class ProjectList(ApiModel):
    items: list[ProjectRead]
    total: int


class FileEntry(ApiModel):
    path: str
    is_dir: bool
    size: int


class FileList(ApiModel):
    area: Area
    items: list[FileEntry]
    truncated: bool


class FileContent(ApiModel):
    area: Area
    path: str
    size: int
    content: str
    truncated: bool


class AreaQuery(ApiModel):
    model_config = ConfigDict(extra="ignore")

    area: Area


class ContentQuery(AreaQuery):
    path: str
