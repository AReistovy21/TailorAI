"""API shape of plugins, secrets and control files."""

from typing import Any, Literal

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel
from app.lab.plugins.manifest import SecretName

type Source = Literal["builtin", "user"]
type FileKind = Literal["agents", "skill", "prompt", "node"]


class _Strict(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")


class McpPluginCreate(_Strict):
    # Both are checked by the service (manifest_invalid, command_invalid).
    manifest: dict[str, Any]
    command: object


class SecretWrite(_Strict):
    value: str = Field(min_length=1, max_length=8192)


class ControlFileWrite(_Strict):
    content: str = Field(max_length=65_536)


class PluginRead(ApiModel):
    plugin_id: str
    name: str
    version: str
    kind: Literal["mcp", "native"]
    capabilities: list[str]
    nodes: list[dict[str, Any]]
    permissions: dict[str, Any]
    required_secrets: list[SecretName]
    secrets_set: list[str]
    source: Source


class PluginList(ApiModel):
    items: list[PluginRead]
    total: int


class ControlFile(ApiModel):
    path: str
    kind: FileKind
    size: int
    sha256: str
    valid: bool
    error: str | None = None


class HooksState(ApiModel):
    valid: bool
    count: int
    error: str | None = None


class ControlScan(ApiModel):
    files: list[ControlFile]
    hooks: HooksState
    hash: str


class ComposedInstructions(ApiModel):
    text: str
    files: list[str]
    hash: str


class ControlPathQuery(ApiModel):
    model_config = ConfigDict(extra="ignore")

    path: str = Field(max_length=512)


class ComposeQuery(ApiModel):
    model_config = ConfigDict(extra="ignore")

    node_id: str | None = Field(default=None, max_length=100)
    role: str | None = Field(default=None, max_length=64)
