"""The plugins one workflow run may call, their secrets and their lifetime.

Secrets come only from the `CredentialBroker` and go only to the plugin
process; every text that leaves through here is redacted with them.
"""

import asyncio
import logging
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.hf_token.crypto import TokenCipher
from app.lab.harness_plugins import service as plugins_service
from app.lab.plugins.broker import (
    ApprovalPolicy,
    CredentialBroker,
    Decision,
    MissingSecretError,
    SecretStore,
    redact,
)
from app.lab.plugins.http_api import HttpApiPlugin, Transport, urllib_transport
from app.lab.plugins.manifest import PluginManifest
from app.lab.plugins.presets import get_preset
from app.lab.plugins.protocols import Plugin, ToolResult
from app.lab.plugins.registry import PluginRegistry, UnknownPluginError
from app.lab.workflows.engine import NodeFailure

SANDBOX_LAUNCHER_MESSAGE = "MCP servers need the sandbox launcher, not built yet."

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StoredPlugin:
    """A plugin the user registered: its manifest and its command argument list."""

    manifest: PluginManifest
    command: list[str]


class PluginSource(Protocol):
    """The user's stored plugins and their secrets."""

    def find(self, plugin_id: str) -> StoredPlugin | None:
        """The stored plugin, or None."""
        ...

    def secrets(self, plugin_id: str) -> SecretStore:
        """The plugin's secret values."""
        ...


class McpLauncher(Protocol):
    """Builds the process of a stored MCP plugin (not started yet)."""

    def launch(self, stored: StoredPlugin, secrets: Mapping[str, str]) -> Plugin:
        """A plugin for `stored` whose process gets `secrets`; raises when refused."""
        ...


class McpLaunchRefusedError(RuntimeError):
    """The launcher does not start this plugin."""


class SandboxOnlyLauncher:
    """Production launcher: a stored argv is user input, never run on the host."""

    # shortcut: refuses every MCP server; upgrade with a launcher that starts the
    # server inside the D3 sandbox (P12.7+).
    def launch(self, stored: StoredPlugin, secrets: Mapping[str, str]) -> Plugin:
        raise McpLaunchRefusedError(SANDBOX_LAUNCHER_MESSAGE)


class NativeLauncher:
    """Builds the HTTP API plugin of a stored preset; MCP servers stay refused."""

    def __init__(self, transport: Transport = urllib_transport) -> None:
        self._transport = transport

    def launch(self, stored: StoredPlugin, secrets: Mapping[str, str]) -> Plugin:
        if stored.manifest.kind != "native":
            return SandboxOnlyLauncher().launch(stored, secrets)
        # the spec comes from the catalog by id: the stored row (hosts, paths,
        # nodes) is user data and is never used to build a call
        preset = get_preset(stored.manifest.id)
        if preset is None:
            raise McpLaunchRefusedError("The plugin is not in the catalog.")
        return HttpApiPlugin(preset, secrets, self._transport)


_MODES: dict[str, Decision] = {"allow": "allow", "ask": "ask", "deny": "deny"}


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
        tool_modes: Mapping[str, Mapping[str, str]] | None = None,
    ) -> None:
        self._enabled = enabled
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
        """The approval decision for one tool of the plugin."""
        stored = self._modes.get(manifest.id, {}).get(tool)
        # a value written outside the API is ignored, never trusted
        return self._policy.decide(manifest, tool, _MODES.get(stored or ""))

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
                registry.get(plugin_id)
                return registry
            except UnknownPluginError:
                pass
        stored = self._source.find(plugin_id)
        if stored is None:
            raise NodeFailure("plugin_not_available", "The plugin is not available.")
        secrets = self.resolve_secrets(stored.manifest)
        try:
            plugin = self._launcher.launch(stored, secrets)
        except McpLaunchRefusedError as error:
            raise NodeFailure("plugin_not_available", str(error)) from None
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
        async def load() -> tuple[PluginManifest, list[str]] | None:
            async with self._maker() as session:
                return await plugins_service.stored_plugin(
                    session, self._owner_id, plugin_id
                )

        found = asyncio.run(load())
        if found is None:
            return None
        if found[0].kind == "native":
            # approval, secrets and redaction follow the catalog, like the call itself
            preset = get_preset(plugin_id)
            return None if preset is None else StoredPlugin(preset.manifest(), found[1])
        return StoredPlugin(*found)

    def secrets(self, plugin_id: str) -> SecretStore:
        if plugin_id not in self._enabled:
            return _Values({})

        async def load() -> dict[str, str]:
            async with self._maker() as session:
                return await plugins_service.plugin_secrets(
                    session, self._cipher, self._owner_id, plugin_id
                )

        return _Values(asyncio.run(load()))
