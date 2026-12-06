"""API shape of plugins, secrets and control files."""

from typing import Any, Literal

from pydantic import ConfigDict, Field, field_validator

from app.core.schemas import ApiModel
from app.lab.plugins.manifest import PluginId, SecretName
from app.lab.plugins.remote_mcp import (
    MAX_TOOLS,
    MAX_URL_CHARS,
    TOOL_NAME_PATTERN,
    check_auth_header,
)

type Source = Literal["builtin", "user"]
type FileKind = Literal["agents", "skill", "prompt", "node"]
type ToolKind = Literal["read", "write", "destructive"]
type ToolDecisionValue = Literal["allow", "ask", "deny"]


class _Strict(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")


class McpPluginCreate(_Strict):
    # Both are checked by the service (manifest_invalid, command_invalid).
    manifest: dict[str, Any]
    command: object


class PresetInstall(_Strict):
    preset_id: str = Field(max_length=100)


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


class PresetTool(ApiModel):
    id: str
    title: str
    writes: bool
    destructive: bool


class PresetRead(ApiModel):
    preset_id: str
    group: Literal["code_host", "cloud", "data", "tools"]
    name: str
    description: str
    capabilities: list[str]
    required_secrets: list[SecretName]
    network_hosts: list[str]
    tools: list[PresetTool]
    installed: bool


class PresetList(ApiModel):
    items: list[PresetRead]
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


# ---- remote MCP servers and tool policies (P12.12) ----


class RemoteMcpCreate(_Strict):
    plugin_id: PluginId
    name: str = Field(min_length=1, max_length=200)
    # checked by the service (url_not_allowed)
    url: str = Field(min_length=1, max_length=MAX_URL_CHARS)
    auth_header: str = Field(default="Authorization", min_length=1, max_length=100)
    # one header line: no control characters
    token: str | None = Field(
        default=None, min_length=1, max_length=8192, pattern=r"^[^\x00-\x1f\x7f]+$"
    )

    @field_validator("auth_header")
    @classmethod
    def _header(cls, name: str) -> str:
        return check_auth_header(name)


class RemoteMcpRead(ApiModel):
    plugin_id: str
    name: str
    url: str
    host: str
    auth_header: str
    has_token: bool
    tool_count: int


class RemoteMcpList(ApiModel):
    items: list[RemoteMcpRead]
    total: int


class ToolPolicy(ApiModel):
    name: str
    description: str
    kind: ToolKind
    decision: ToolDecisionValue


class ToolPolicyList(ApiModel):
    items: list[ToolPolicy]
    total: int


class ToolDecision(_Strict):
    name: str = Field(pattern=TOOL_NAME_PATTERN, max_length=128)
    decision: ToolDecisionValue


class ToolPolicyUpdate(_Strict):
    items: list[ToolDecision] = Field(max_length=MAX_TOOLS)
