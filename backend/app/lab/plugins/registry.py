"""The plugin registry: lookup by id or capability, and guarded tool calls.

Every call goes through a timeout and a per-plugin circuit breaker; a crashing or
hanging plugin never raises into the caller, it gives a failed `ToolResult`.

Callers must pass `ToolResult.content` through `redact` (done by the runner layer,
P12.3c).
"""

import builtins
import logging
import threading
import time
from collections.abc import Callable, Mapping

from app.lab.plugins.manifest import Capability
from app.lab.plugins.protocols import Plugin, ToolResult

type Clock = Callable[[], float]

logger = logging.getLogger(__name__)


class DuplicatePluginError(ValueError):
    """A plugin with this id is already registered."""


class UnknownPluginError(LookupError):
    """No plugin with this id is registered."""


class CircuitBreaker:
    """Opens after `failure_threshold` consecutive failures for `reset_after_s`.

    After the open period one trial call is let through (half-open): success
    closes the breaker, failure opens it again for a full period.
    """

    def __init__(
        self, failure_threshold: int, reset_after_s: float, clock: Clock
    ) -> None:
        self._threshold = failure_threshold
        self._reset_after_s = reset_after_s
        self._clock = clock
        self._failures = 0
        self._opened_at: float | None = None
        self._trial_running = False
        self._lock = threading.Lock()

    def allow(self) -> bool:
        """True when a call may go through now."""
        with self._lock:
            if self._opened_at is None:
                return True
            if (
                self._trial_running
                or self._clock() - self._opened_at < self._reset_after_s
            ):
                return False
            self._trial_running = True
            return True

    def record_success(self) -> None:
        """A call succeeded: close the breaker."""
        with self._lock:
            self._failures = 0
            self._opened_at = None
            self._trial_running = False

    def record_failure(self) -> None:
        """A call failed: count it; open at the threshold or after a failed trial."""
        with self._lock:
            self._failures += 1
            if self._trial_running or self._failures >= self._threshold:
                self._opened_at = self._clock()
            self._trial_running = False


class PluginRegistry:
    """Registered plugins by id, each with its own circuit breaker."""

    def __init__(
        self,
        timeout_s: float = 30.0,
        failure_threshold: int = 3,
        reset_after_s: float = 30.0,
        clock: Clock = time.monotonic,
    ) -> None:
        self._timeout_s = timeout_s
        self._failure_threshold = failure_threshold
        self._reset_after_s = reset_after_s
        self._clock = clock
        self._plugins: dict[str, Plugin] = {}
        self._breakers: dict[str, CircuitBreaker] = {}

    def register(self, plugin: Plugin) -> None:
        """Add a plugin; `DuplicatePluginError` when the id is taken."""
        plugin_id = plugin.manifest.id
        if plugin_id in self._plugins:
            raise DuplicatePluginError(f"plugin {plugin_id} is already registered")
        self._plugins[plugin_id] = plugin
        self._breakers[plugin_id] = CircuitBreaker(
            self._failure_threshold, self._reset_after_s, self._clock
        )

    def unregister(self, plugin_id: str) -> None:
        """Remove a plugin; `UnknownPluginError` when absent."""
        self.get(plugin_id)
        del self._plugins[plugin_id]
        del self._breakers[plugin_id]

    def get(self, plugin_id: str) -> Plugin:
        """The plugin with this id; `UnknownPluginError` when absent."""
        if plugin_id not in self._plugins:
            raise UnknownPluginError(f"plugin {plugin_id} is not registered")
        return self._plugins[plugin_id]

    def list(self) -> builtins.list[Plugin]:
        """Every plugin, sorted by id."""
        return [self._plugins[k] for k in sorted(self._plugins)]

    def by_capability(self, capability: Capability) -> builtins.list[Plugin]:
        """Plugins that declare `capability`, sorted by id."""
        return [p for p in self.list() if capability in p.manifest.capabilities]

    def call_tool(
        self, plugin_id: str, name: str, args: Mapping[str, object]
    ) -> ToolResult:
        """Call a tool behind the timeout and breaker; never raises."""
        plugin = self._plugins.get(plugin_id)
        breaker = self._breakers.get(plugin_id)
        if plugin is None or breaker is None:
            return ToolResult(
                ok=False, content="plugin not registered", error="unknown_plugin"
            )
        if not breaker.allow():
            return ToolResult(
                ok=False, content="plugin is paused", error="circuit_open"
            )
        result, crashed = self._call_with_timeout(plugin, name, args)
        # a failed ToolResult is an answer; only crashes and timeouts trip the breaker
        if crashed:
            breaker.record_failure()
        else:
            breaker.record_success()
        return result

    def _call_with_timeout(
        self, plugin: Plugin, name: str, args: Mapping[str, object]
    ) -> tuple[ToolResult, bool]:
        """The result and whether the plugin crashed or timed out."""
        box: list[tuple[ToolResult, bool]] = []

        def target() -> None:
            try:
                box.append((plugin.call_tool(name, args), False))
            except Exception as exc:  # noqa: BLE001  # a plugin crash becomes a result
                # the message may carry a secret: log the type only
                logger.warning(
                    "plugin %s tool %s failed: %s",
                    plugin.manifest.id,
                    name,
                    type(exc).__name__,
                )
                failed = ToolResult(
                    ok=False, content="plugin failed", error="plugin_error"
                )
                box.append((failed, True))

        # shortcut: a timed-out native plugin keeps running in its daemon thread
        # (Python cannot kill a thread); MCP plugins kill their own process on timeout.
        worker = threading.Thread(target=target, daemon=True)
        worker.start()
        worker.join(self._timeout_s)
        if not box:
            logger.warning("plugin %s tool %s timed out", plugin.manifest.id, name)
            return ToolResult(
                ok=False, content="plugin timed out", error="timeout"
            ), True
        return box[0]
