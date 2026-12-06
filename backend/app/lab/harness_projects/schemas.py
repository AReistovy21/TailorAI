"""API shape of harness projects."""

import re
from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.schemas import ApiModel
from app.lab.plugins.manifest import TOOL_NAME_PATTERN

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Area = Literal["work", "control"]


class _Strict(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")


# the MCP tool names of NodeSpec ids (P12.12: remote tools may hold capitals)
_TOOL_KEY = re.compile(TOOL_NAME_PATTERN)


class PluginRef(_Strict):
    plugin_id: str = Field(
        min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9._-]*$"
    )
    enabled: bool
    # the user's choice per tool; an absent tool keeps the default of the tool
    tools: dict[str, Literal["allow", "ask", "deny"]] = Field(default_factory=dict)

    @field_validator("tools")
    @classmethod
    def _tool_keys(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) > 100 or not all(_TOOL_KEY.fullmatch(k) for k in value):
            raise ValueError("at most 100 tools, named A-Z, a-z, 0-9, ., _ and -")
        return value


_GIT_NAME = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
_REMOTE_URL = re.compile(r"^(https://|ssh://|[\w.-]+@[\w.-]+:)\S+$")


class ProjectSource(_Strict):
    kind: Literal["local", "github", "bitbucket", "other"]
    repository: str | None = Field(default=None, max_length=300)
    branch: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def _coherent(self) -> Self:
        if self.kind == "local":
            if self.repository is not None or self.branch is not None:
                raise ValueError("A local source has no repository or branch.")
            return self
        if self.repository is None:
            raise ValueError("repository is required.")
        pattern = _REMOTE_URL if self.kind == "other" else _GIT_NAME
        if not pattern.match(self.repository):
            raise ValueError("repository has an invalid format.")
        return self


def _unique_plugins(plugins: list[PluginRef] | None) -> list[PluginRef] | None:
    if plugins is not None and len({p.plugin_id for p in plugins}) != len(plugins):
        raise ValueError("a plugin can appear only once")
    return plugins


class ProjectCreate(_Strict):
    name: Name
    inference_profile_id: UUID | None = None
    model_download_id: UUID | None = None
    source: ProjectSource | None = None
    plugins: list[PluginRef] = Field(default_factory=list, max_length=50)

    _unique = field_validator("plugins")(_unique_plugins)


class ProjectUpdate(_Strict):
    """Every field optional; read it with `model_dump(exclude_unset=True)`."""

    name: Name | None = None
    inference_profile_id: UUID | None = None
    model_download_id: UUID | None = None
    source: ProjectSource | None = None
    plugins: list[PluginRef] | None = Field(default=None, max_length=50)

    _unique = field_validator("plugins")(_unique_plugins)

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
    model_download_id: UUID | None
    source: ProjectSource | None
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
