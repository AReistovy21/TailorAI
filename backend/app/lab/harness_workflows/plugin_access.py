"""The plugins one workflow run may call, their secrets and their lifetime.

Secrets come only from the `CredentialBroker` and go only to the plugin
process; every text that leaves through here is redacted with them.
"""

import asyncio
import logging
import threading
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import ServiceUnavailableError
from app.core.hf_token.crypto import TokenCipher
from app.lab.harness_plugins import service as plugins_service
from app.lab.harness_plugins.service import PluginRecord
from app.lab.plugins.broker import (
    ApprovalPolicy,
    CredentialBroker,
    Decision,
    MissingSecretError,
    SecretStore,
    redact,
)
from app.lab.plugins.control_files import (
    CONTROL_FILES_PLUGIN_ID,
    ControlFilesPlugin,
    control_files_manifest,
)
from app.lab.plugins.http_api import HttpApiPlugin, Transport, urllib_transport
from app.lab.plugins.manifest import PluginManifest
from app.lab.plugins.mcp import DEFAULT_ENV_ALLOWLIST
from app.lab.plugins.presets import get_preset
from app.lab.plugins.protocols import Plugin, ToolResult
from app.lab.plugins.registry import PluginRegistry, UnknownPluginError
from app.lab.plugins.remote_mcp import RemoteMcpConnector, RemoteMcpPlugin, RemoteSpec
from app.lab.plugins.sandboxed_mcp import SandboxedMcpPlugin
from app.lab.sandbox.service import SandboxLimits, StdioContainer
from app.lab.workflows.engine import NodeFailure

# The container's lifetime; a later call after it starts a new one.
MCP_LIFETIME_S = 900.0
# Node needs threads and room for the unpacked package (home tmpfs counts in memory).
MCP_LIMITS = SandboxLimits(
    timeout_s=MCP_LIFETIME_S, cpus=0.5, memory_mb=1024, pids=128, tmpfs_mb=512
)
MCP_MAX_LINE_BYTES = 65_536
# MCP containers running at once on this app process, all users together.
# shortcut: one global count, not per owner; upgrade if users starve each other.
MCP_SLOTS = threading.BoundedSemaphore(2)
# What the container runtime CLI (not the container) needs from the host env.
RUNTIME_CLI_ENV: tuple[str, ...] = (
    *DEFAULT_ENV_ALLOWLIST,
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "PROGRAMDATA",
    "SYSTEMDRIVE",
    "XDG_RUNTIME_DIR",
    "DOCKER_HOST",
    "DOCKER_CONTEXT",
    "DOCKER_CONFIG",
    "DOCKER_CERT_PATH",
    "DOCKER_TLS_VERIFY",
    "CONTAINER_HOST",
)
# A secret is in the CLI's env too: these names would steer the runtime itself.
# shortcut: a fixed list of known runtime/Go variables; upgrade if a runtime adds
# more. Go variables are refused by exact name, so GOOGLE_API_KEY stays usable.
_CLI_RESERVED_PREFIXES: tuple[str, ...] = (
    "DOCKER",
    "PODMAN",
    "CONTAINER",
    "BUILDKIT",
    "XDG_",
    "REGISTRIES_",
    "REGISTRY",
    "OTEL_",
    "STORAGE_",
)
_CLI_RESERVED_NAMES: frozenset[str] = frozenset(
    {
        "TMPDIR",
        "GODEBUG",
        "GOGC",
        "GOMAXPROCS",
        "GOMEMLIMIT",
        "GOTRACEBACK",
        "GOCOVERDIR",
        "GOFLAGS",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "ALL_PROXY",
        *RUNTIME_CLI_ENV,
    }
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StoredPlugin:
    """A plugin the user registered: its manifest, its command argument list (stdio
    servers), where it lives (remote servers) and the user's per-tool decisions."""

    manifest: PluginManifest
    command: list[str]
    remote: RemoteSpec | None = None
    tool_policies: Mapping[str, str] = field(default_factory=dict)


class PluginSource(Protocol):
    """The user's stored plugins and their secrets."""

    def find(self, plugin_id: str) -> StoredPlugin | None:
        """The stored plugin, or None."""
        ...

    def secrets(self, plugin_id: str) -> SecretStore:
        """The plugin's secret values."""
        ...


class McpLauncher(Protocol):
    """Builds the process of a stored plugin (not started yet)."""

    def launch(
        self, stored: StoredPlugin, secrets: Mapping[str, str], workdir: Path
    ) -> Plugin:
        """A plugin for `stored` whose process gets `secrets` and may see only
        `workdir` (the project's `work/`); raises when refused."""
        ...


class McpLaunchRefusedError(RuntimeError):
    """The launcher does not start this plugin; `code` is the node's error code."""

    def __init__(self, message: str, code: str = "plugin_not_available") -> None:
        super().__init__(message)
        self.code = code


class StdioSandbox(Protocol):
    """The part of the D3 sandbox that runs a long-lived stdio server."""

    def stdio_container(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits,
        env_names: Sequence[str],
        network: bool,
    ) -> StdioContainer:
        """The container command, not started."""
        ...

    def kill(self, container: StdioContainer) -> None:
        """Kill and remove the container."""
        ...


def _steers_runtime_cli(name: str) -> bool:
    upper = name.upper()
    return upper in _CLI_RESERVED_NAMES or upper.startswith(_CLI_RESERVED_PREFIXES)


class SandboxMcpLauncher:
    """Starts a user MCP server only inside the D3 container (D16): full network
    access (owner decision 2026-12-07), read-only root, `work/` mounted read-only,
    secrets passed by name only."""

    def __init__(
        self, sandbox: StdioSandbox, slots: threading.BoundedSemaphore = MCP_SLOTS
    ) -> None:
        self._sandbox = sandbox
        self._slots = slots

    def launch(
        self, stored: StoredPlugin, secrets: Mapping[str, str], workdir: Path
    ) -> Plugin:
        if any(_steers_runtime_cli(name) for name in secrets):
            raise McpLaunchRefusedError(
                "A secret name of this plugin is reserved for the container runtime."
            )
        # a work/ linked out of its project must not be mounted
        if not workdir.resolve().is_relative_to(workdir.parent.resolve()):
            raise McpLaunchRefusedError("The project's work folder is not valid.")
        if not self._slots.acquire(blocking=False):
            raise McpLaunchRefusedError(
                "Too many plugin servers are running, try again shortly."
            )
        try:
            return self._build(stored, secrets, workdir)
        except BaseException:
            self._slots.release()
            raise

    def _build(
        self, stored: StoredPlugin, secrets: Mapping[str, str], workdir: Path
    ) -> Plugin:
        try:
            container = self._sandbox.stdio_container(
                stored.command, workdir, MCP_LIMITS, sorted(secrets), network=True
            )
        except ServiceUnavailableError as error:
            raise McpLaunchRefusedError(error.message, error.code) from None
        except ValueError:  # UnsafePathError included; the text may hold a path
            raise McpLaunchRefusedError(
                "The plugin command or work folder is not valid."
            ) from None
        return SandboxedMcpPlugin(
            stored.manifest,
            container.argv,
            kill_container=lambda: self._sandbox.kill(container),
            lifetime_s=MCP_LIFETIME_S,
            release=self._slots.release,
            secrets=secrets,
            env_allowlist=RUNTIME_CLI_ENV,
            max_line_bytes=MCP_MAX_LINE_BYTES,
        )


class NativeLauncher:
    """Builds the HTTP API plugin of a stored preset and the client of a remote MCP
    server (both on the host, no user code); stdio MCP servers go to `mcp`."""

    def __init__(
        self,
        mcp: McpLauncher,
        transport: Transport = urllib_transport,
        remote: RemoteMcpConnector | None = None,
    ) -> None:
        self._mcp = mcp
        self._transport = transport
        self._remote = remote if remote is not None else RemoteMcpConnector()

    def launch(
        self, stored: StoredPlugin, secrets: Mapping[str, str], workdir: Path
    ) -> Plugin:
        if stored.remote is not None:
            # the URL is checked again (scheme, port, host = manifest host) on start
            return RemoteMcpPlugin(
                stored.manifest,
                stored.remote.url,
                stored.remote.auth_header,
                secrets,
                self._remote,
            )
        if stored.manifest.kind != "native":
            return self._mcp.launch(stored, secrets, workdir)
        if stored.manifest.id == CONTROL_FILES_PLUGIN_ID:
            return ControlFilesPlugin(workdir.parent / "control")
        # the spec comes from the catalog by id: the stored row (hosts, paths,
        # nodes) is user data and is never used to build a call
        preset = get_preset(stored.manifest.id)
        if preset is None:
            raise McpLaunchRefusedError("The plugin is not in the catalog.")
        return HttpApiPlugin(preset, secrets, self._transport)


_MODES: dict[str, Decision] = {"allow": "allow", "ask": "ask", "deny": "deny"}
_STRICTNESS: tuple[Decision, ...] = ("allow", "ask", "deny")


class RunPlugins:
    """Plugin access of one run: shared plugins, then lazily started MCP plugins."""

    def __init__(
        self,
        shared: PluginRegistry,
        source: PluginSource,
        launcher: McpLauncher,
        run_registry: PluginRegistry | None = None,
        *,
        enabled: frozenset[str],
        workdir: Path,
        tool_modes: Mapping[str, Mapping[str, str]] | None = None,
    ) -> None:
        self._enabled = enabled
        self._workdir = workdir
        self._modes = tool_modes or {}
        self._shared = shared
        self._source = source
        self._launcher = launcher
        self._run = run_registry if run_registry is not None else PluginRegistry()
        self._policy = ApprovalPolicy()
        self._secrets: dict[str, dict[str, str]] = {}

    def manifest(self, plugin_id: str) -> PluginManifest:
        """The plugin's manifest; `plugin_not_available` when there is none."""
        self._require_enabled(plugin_id)
        for registry in (self._shared, self._run):
            try:
                return registry.get(plugin_id).manifest
            except UnknownPluginError:
                pass
        stored = self._source.find(plugin_id)
        if stored is None:
            raise NodeFailure("plugin_not_available", "The plugin is not available.")
        return stored.manifest

    def decide(self, manifest: PluginManifest, tool: str) -> str:
        """The approval decision for one tool: the stricter of the project's mode
        and the plugin's saved decision, else the manifest default."""
        stored = self._source.find(manifest.id)
        saved = (
            self._modes.get(manifest.id, {}).get(tool),
            None if stored is None else stored.tool_policies.get(tool),
        )
        # a value written outside the API is ignored, never trusted
        chosen = [_MODES[v] for v in saved if v in _MODES]
        override = max(chosen, key=_STRICTNESS.index) if chosen else None
        return self._policy.decide(manifest, tool, override)

    def resolve_secrets(self, manifest: PluginManifest) -> dict[str, str]:
        """The plugin's secrets (once per run); `secret_missing` names the unset."""
        if manifest.id not in self._secrets:
            store = self._source.secrets(manifest.id)
            try:
                self._secrets[manifest.id] = CredentialBroker(store).resolve(manifest)
            except MissingSecretError as error:
                raise NodeFailure("secret_missing", str(error)) from None
        return self._secrets[manifest.id]

    def preload(self, plugin_ids: Iterable[str]) -> None:
        """Resolve the secrets of the run's plugins up front, so every event is
        redacted; a missing plugin or secret fails its node later, not the run."""
        for plugin_id in plugin_ids:
            try:
                self.resolve_secrets(self.manifest(plugin_id))
            except NodeFailure:
                logger.info("plugin secrets not preloaded")

    def redact(self, text: str) -> str:
        """`text` without any secret this run resolved."""
        return redact(text, (v for s in self._secrets.values() for v in s.values()))

    def redact_value(self, value: object) -> object:
        """A JSON value with every string redacted."""
        if isinstance(value, str):
            return self.redact(value)
        if isinstance(value, list):
            return [self.redact_value(v) for v in value]
        if isinstance(value, dict):
            return {self.redact(str(k)): self.redact_value(v) for k, v in value.items()}
        return value

    def call(self, plugin_id: str, tool: str, args: Mapping[str, object]) -> ToolResult:
        """Call a tool (starting its plugin on first use); the result is redacted."""
        registry = self._registry_for(plugin_id)
        result = registry.call_tool(plugin_id, tool, args)
        return ToolResult(result.ok, self.redact(result.content), result.error)

    def call_tool(
        self, plugin_id: str, name: str, args: Mapping[str, object]
    ) -> ToolResult:
        """`HookTools` for hooks: read-only tools only (no approval); never raises."""
        try:
            manifest = self.manifest(plugin_id)
            if self.decide(manifest, name) != "allow":
                message = "hooks may call tools set to allow only"
                return ToolResult(ok=False, content=message, error="approval_required")
            self.resolve_secrets(manifest)
            return self.call(plugin_id, name, args)
        except NodeFailure as error:
            return ToolResult(
                ok=False, content=self.redact(str(error)), error=error.code
            )

    def close(self) -> None:
        """Stop every plugin this run started."""
        for plugin in self._run.list():
            self._discard(plugin)

    def _discard(self, plugin: Plugin) -> None:
        try:
            plugin.stop()
        except Exception as exc:  # noqa: BLE001  # stopping the others matters more
            logger.warning("plugin stop failed: %s", type(exc).__name__)
        self._run.unregister(plugin.manifest.id)

    def _require_enabled(self, plugin_id: str) -> None:
        if plugin_id not in self._enabled:
            raise NodeFailure("plugin_not_available", "The plugin is not available.")

    def _registry_for(self, plugin_id: str) -> PluginRegistry:
        self._require_enabled(plugin_id)
        for registry in (self._shared, self._run):
            try:
                found = registry.get(plugin_id)
            except UnknownPluginError:
                continue
            if registry is self._shared or found.health():
                return registry
            # lifetime over or crashed: the next call starts a fresh one
            self._discard(found)
        stored = self._source.find(plugin_id)
        if stored is None:
            raise NodeFailure("plugin_not_available", "The plugin is not available.")
        secrets = self.resolve_secrets(stored.manifest)
        try:
            plugin = self._launcher.launch(stored, secrets, self._workdir)
        except McpLaunchRefusedError as error:
            raise NodeFailure(error.code, str(error)) from None
        try:
            plugin.start()
        except Exception as exc:  # noqa: BLE001  # the text may hold a secret
            logger.warning("plugin start failed: %s", type(exc).__name__)
            try:
                plugin.stop()
            except Exception:  # noqa: BLE001  # the text may hold a secret
                logger.warning("plugin stop failed after a failed start")
            raise NodeFailure(
                "plugin_not_available", "The plugin could not start."
            ) from None
        self._run.register(plugin)
        return self._run


class _Values:
    def __init__(self, values: Mapping[str, str]) -> None:
        self._values = dict(values)

    def get(self, name: str) -> str | None:
        return self._values.get(name)


class StoredPlugins:
    """`PluginSource` over the Lab database (rows and encrypted secrets of P12.2b)."""

    def __init__(
        self,
        maker: async_sessionmaker[AsyncSession],
        cipher: TokenCipher | None,
        owner_id: uuid.UUID,
        enabled: frozenset[str],
    ) -> None:
        self._enabled = enabled
        self._maker = maker
        self._cipher = cipher
        self._owner_id = owner_id
        # read once per run: an edit between ask and approve must not change what runs
        self._found: dict[str, StoredPlugin | None] = {}

    def find(self, plugin_id: str) -> StoredPlugin | None:
        if plugin_id not in self._enabled:
            return None
        if plugin_id not in self._found:
            self._found[plugin_id] = self._load(plugin_id)
        return self._found[plugin_id]

    def _load(self, plugin_id: str) -> StoredPlugin | None:
        async def load() -> PluginRecord | None:
            async with self._maker() as session:
                return await plugins_service.stored_plugin(
                    session, self._owner_id, plugin_id
                )

        found = asyncio.run(load())
        if found is None:
            return None
        manifest = found.manifest
        if manifest.kind == "native":
            # approval, secrets and redaction follow the catalog, like the call itself
            if plugin_id == CONTROL_FILES_PLUGIN_ID:
                manifest = control_files_manifest()
            else:
                preset = get_preset(plugin_id)
                if preset is None:
                    return None
                manifest = preset.manifest()
        return StoredPlugin(manifest, found.command, found.remote, found.tool_policies)

    def secrets(self, plugin_id: str) -> SecretStore:
        if plugin_id not in self._enabled:
            return _Values({})

        async def load() -> dict[str, str]:
            async with self._maker() as session:
                return await plugins_service.plugin_secrets(
                    session, self._cipher, self._owner_id, plugin_id
                )

        return _Values(asyncio.run(load()))
