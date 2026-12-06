"""A user MCP server run inside the D3 sandbox container (decision D16).

The container image has Python only and no network at run time, so Node-based
servers (npx, node) cannot start there: they are refused with a clear reason.
"""

import re
import threading
from collections.abc import Callable, Mapping, Sequence

from app.lab.plugins.manifest import PluginManifest
from app.lab.plugins.mcp import (
    DEFAULT_ENV_ALLOWLIST,
    MAX_LINE_BYTES,
    McpError,
    McpPlugin,
)

NODE_COMMANDS: frozenset[str] = frozenset(
    {"node", "nodejs", "npx", "npm", "pnpm", "pnpx", "yarn", "bun", "bunx", "deno"}
)
NODE_UNSUPPORTED_MESSAGE: str = (
    "Node-based MCP servers (npx, node) are not available in this version: the "
    "sandbox has Python only and no network access. Use a Python server "
    "(python -m <module>) or a script in the project's work folder."
)
_SUFFIX_RE = re.compile(r"\.(exe|cmd|bat|ps1)$")


def unsupported_command(command: Sequence[str]) -> str | None:
    """Why the sandbox cannot run `command`, or None."""
    name = re.split(r"[\\/]", command[0])[-1].lower() if command else ""
    return (
        NODE_UNSUPPORTED_MESSAGE if _SUFFIX_RE.sub("", name) in NODE_COMMANDS else None
    )


class SandboxedMcpPlugin(McpPlugin):
    """An `McpPlugin` whose argv starts a container: every stop kills the container
    too (killing the runtime CLI alone may leave it running), and it is stopped
    when `lifetime_s` is over. The first stop also calls `release` (the launch
    slot); a released plugin never starts again."""

    def __init__(
        self,
        manifest: PluginManifest,
        argv: Sequence[str],
        *,
        kill_container: Callable[[], None],
        lifetime_s: float,
        release: Callable[[], None] = lambda: None,
        secrets: Mapping[str, str] | None = None,
        env_allowlist: Sequence[str] = DEFAULT_ENV_ALLOWLIST,
        call_timeout_s: float = 30.0,
        max_line_bytes: int = MAX_LINE_BYTES,
    ) -> None:
        super().__init__(
            manifest,
            argv,
            secrets=secrets,
            env_allowlist=env_allowlist,
            call_timeout_s=call_timeout_s,
            max_line_bytes=max_line_bytes,
        )
        self._kill_container = kill_container
        self._release = release
        self._lifetime_s = lifetime_s
        self._spawned = False
        self._released = False
        self._stop_lock = threading.Lock()  # the timer may stop concurrently
        self._timer: threading.Timer | None = None

    def start(self) -> None:
        """Start the container and the lifetime timer."""
        if self.health():
            return
        if self._released:
            raise McpError("the plugin was stopped; launch it again")
        self._spawned = True
        self._timer = threading.Timer(self._lifetime_s, self.stop)
        self._timer.daemon = True
        self._timer.start()
        super().start()

    def stop(self) -> None:
        """Stop the runtime CLI, kill and remove the container, free the slot."""
        super().stop()
        with self._stop_lock:
            timer, self._timer = self._timer, None
            kill, self._spawned = self._spawned, False
            release, self._released = not self._released, True
        if timer is not None:
            timer.cancel()
        try:
            if kill:
                self._kill_container()
        finally:
            if release:
                self._release()
