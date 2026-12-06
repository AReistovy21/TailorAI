"""The plugin port and the capability ports, with their normalized shapes.

A plugin is chosen by capability, not by vendor: an S3 and an Azure adapter both
implement `ObjectStore` and return the same `ObjectRef`s.
"""

import builtins
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

from app.lab.plugins.manifest import PluginManifest


@dataclass(frozen=True)
class ToolSpec:
    """A tool a plugin offers."""

    name: str
    description: str
    input_schema: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolResult:
    """The outcome of a tool call; `error` is a short code when `ok` is false."""

    ok: bool
    content: str
    error: str | None = None


class Plugin(Protocol):
    """A loaded plugin (native or MCP)."""

    @property
    def manifest(self) -> PluginManifest:
        """The validated manifest."""
        ...

    def start(self) -> None:
        """Get ready to serve calls."""
        ...

    def stop(self) -> None:
        """Release every resource (processes included)."""
        ...

    def list_tools(self) -> builtins.list[ToolSpec]:
        """The tools the plugin offers now."""
        ...

    def call_tool(self, name: str, args: Mapping[str, object]) -> ToolResult:
        """Run one tool."""
        ...

    def health(self) -> bool:
        """True when the plugin can serve calls."""
        ...


@dataclass(frozen=True)
class ObjectRef:
    """An object in a bucket or container."""

    container: str
    key: str
    size: int


class ObjectStore(Protocol):
    """Capability `object_store` (S3, Azure Blob, ...)."""

    def get(self, key: str) -> bytes:
        """The object's bytes; `KeyError` when missing."""
        ...

    def put(self, key: str, data: bytes) -> ObjectRef:
        """Write the object, replacing any previous one."""
        ...

    def list(self, prefix: str = "") -> builtins.list[ObjectRef]:
        """Objects whose key starts with `prefix`, sorted by key."""
        ...


@dataclass(frozen=True)
class Repo:
    """A repository on a code host."""

    full_name: str
    default_branch: str


@dataclass(frozen=True)
class PullRequest:
    """A pull request on a code host."""

    repo: str
    number: int
    title: str
    source_branch: str
    target_branch: str
    url: str


class GitHost(Protocol):
    """Capability `git_host` (GitHub, Bitbucket, ...)."""

    def list_repos(self) -> list[Repo]:
        """Repositories the credentials can see."""
        ...

    def create_pull_request(
        self, repo: str, title: str, source_branch: str, target_branch: str
    ) -> PullRequest:
        """Open a pull request; `KeyError` for an unknown repo."""
        ...
