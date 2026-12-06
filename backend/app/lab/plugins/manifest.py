"""The plugin manifest: what a plugin is, offers, needs and may do."""

import re
from collections.abc import Iterable
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

MAX_MANIFEST_BYTES: int = 65_536
ID_PATTERN: str = r"^[a-z0-9][a-z0-9._-]*$"
# One DNS name, lowercase: no wildcard, scheme, path or port.
_HOST_RE = re.compile(
    r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*$"
)

type Capability = Literal[
    "object_store", "git_host", "queue", "compute", "secrets", "tool"
]
# Names a secret must not take: they would change how the server process loads code.
RESERVED_ENV_NAMES: frozenset[str] = frozenset(
    {"PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "LANG"}
)
_RESERVED_ENV_PREFIXES: tuple[str, ...] = ("LD_", "DYLD_", "PYTHON")


def is_reserved_env_name(name: str, extra: Iterable[str] = ()) -> bool:
    """Whether a secret of this name may not be put in a plugin's environment."""
    upper = name.upper()
    return (
        upper in RESERVED_ENV_NAMES
        or upper in {e.upper() for e in extra}
        or upper.startswith(_RESERVED_ENV_PREFIXES)
    )


type PluginId = Annotated[str, Field(pattern=ID_PATTERN, max_length=100)]
# MCP tool names may hold capitals (spec: 1-128 of A-Z a-z 0-9 _ - .)
TOOL_NAME_PATTERN: str = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$"
type ToolName = Annotated[str, Field(pattern=TOOL_NAME_PATTERN)]
type SecretName = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]*$", max_length=100)]


class ManifestTooLargeError(ValueError):
    """The manifest is over `MAX_MANIFEST_BYTES`."""


class _Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True, frozen=True
    )


class NodeSpec(_Model):
    """A node the plugin adds to the graph palette; its id is also the tool name."""

    id: ToolName
    title: str = Field(max_length=200)
    category: str = Field(max_length=100)
    input_schema: dict[str, object] = Field(default_factory=dict)
    writes: bool = False
    destructive: bool = False


class Permissions(_Model):
    """What the plugin may reach and change; the upper bound for its nodes."""

    network_hosts: list[str] = Field(default_factory=list)
    writes: bool = False
    destructive: bool = False

    @field_validator("network_hosts")
    @classmethod
    def _exact_hosts(cls, hosts: list[str]) -> list[str]:
        for host in hosts:
            if len(host) > 253 or not _HOST_RE.fullmatch(host):
                raise ValueError("network hosts must be exact host names")
        return hosts


class PluginManifest(_Model):
    """A validated plugin manifest (camelCase in JSON)."""

    id: PluginId
    name: str = Field(min_length=1, max_length=200)
    version: str = Field(min_length=1, max_length=50)
    kind: Literal["mcp", "native"]
    capabilities: list[Capability]
    nodes: list[NodeSpec] = Field(default_factory=list)
    settings_schema: dict[str, object] = Field(default_factory=dict)
    required_secrets: list[SecretName] = Field(default_factory=list)
    permissions: Permissions = Field(default_factory=Permissions)

    @field_validator("required_secrets")
    @classmethod
    def _no_reserved_secret_names(cls, names: list[str]) -> list[str]:
        for name in names:
            if is_reserved_env_name(name):
                raise ValueError(f"secret name {name} is reserved")
        return names

    @model_validator(mode="after")
    def _nodes_within_permissions(self) -> Self:
        ids = [node.id for node in self.nodes]
        if len(ids) != len(set(ids)):
            raise ValueError("node ids must be unique")
        for node in self.nodes:
            if node.writes and not self.permissions.writes:
                raise ValueError(f"node {node.id} writes but the plugin does not")
            if node.destructive and not self.permissions.destructive:
                raise ValueError(f"node {node.id} is destructive but the plugin is not")
        return self


def parse_manifest(raw: str | bytes) -> PluginManifest:
    """Validate a manifest JSON document; `ManifestTooLargeError` over 64 KiB."""
    data = raw.encode() if isinstance(raw, str) else raw
    if len(data) > MAX_MANIFEST_BYTES:
        raise ManifestTooLargeError("manifest is over 64 KiB")
    return PluginManifest.model_validate_json(data)
