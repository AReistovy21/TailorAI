"""An MCP server over stdio as a `Plugin`: JSON-RPC 2.0, one JSON object per line.

The server is spawned from an argument list (never a shell) with an environment
allow-list plus only the secrets the broker hands over. Any protocol breach (a
garbage or oversized line, the server exiting, a call over its timeout) kills the
process tree and raises `McpError`.
"""

import builtins
import itertools
import json
import logging
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from app.lab.plugins.manifest import PluginManifest, is_reserved_env_name
from app.lab.plugins.protocols import ToolResult, ToolSpec

DEFAULT_ENV_ALLOWLIST: tuple[str, ...] = (
    "PATH",
    "SYSTEMROOT",
    "TEMP",
    "TMP",
    "HOME",
    "LANG",
)
MAX_LINE_BYTES: int = 1_048_576
# a server can flood notifications: only the newest few are kept
MAX_INBOX: int = 16
PROTOCOL_VERSION: str = "2025-06-18"
KILL_GRACE_S: float = 2.0

logger = logging.getLogger(__name__)


class McpError(RuntimeError):
    """The MCP server broke the protocol, timed out, exited or answered an error."""


@dataclass(frozen=True)
class _Failure:
    reason: str


type _Item = dict[str, object] | _Failure


def _read_lines(stream: IO[bytes], max_bytes: int) -> Iterator[bytes | None]:
    """Lines without their ending; `None` for a line over `max_bytes`."""
    while line := stream.readline(max_bytes + 2):
        stripped = line.rstrip(b"\r\n")
        if len(stripped) > max_bytes:
            yield None
            return
        if stripped:
            yield stripped


def _kill_tree(proc: "subprocess.Popen[bytes]") -> None:
    """taskkill /T on Windows; SIGTERM then SIGKILL to the process group on POSIX."""
    if sys.platform == "win32":
        if proc.poll() is None:  # a reaped pid may already belong to another process
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                check=False,
            )
            proc.kill()
        proc.wait()
        return
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)  # the group outlives its leader: kill it anyway
        except ProcessLookupError:
            break
        if sig == signal.SIGTERM:
            try:
                proc.wait(KILL_GRACE_S)
            except subprocess.TimeoutExpired:
                pass
    proc.wait()


class McpPlugin:
    """A `Plugin` backed by an MCP server process speaking stdio."""

    def __init__(
        self,
        manifest: PluginManifest,
        argv: Sequence[str],
        *,
        secrets: Mapping[str, str] | None = None,
        base_env: Mapping[str, str] | None = None,
        cwd: Path | None = None,
        env_allowlist: Sequence[str] = DEFAULT_ENV_ALLOWLIST,
        call_timeout_s: float = 30.0,
        max_line_bytes: int = MAX_LINE_BYTES,
    ) -> None:
        if isinstance(argv, str) or not argv:
            raise ValueError("argv must be a non-empty argument list")
        self._manifest = manifest
        self._argv = list(argv)
        source = os.environ if base_env is None else base_env
        allowed = {name.upper() for name in env_allowlist}
        self._env = {k: v for k, v in source.items() if k.upper() in allowed}
        for name in secrets or {}:
            if is_reserved_env_name(name, env_allowlist):
                raise ValueError(f"secret name {name} is reserved")
        self._env.update(secrets or {})
        self._cwd = cwd
        self._timeout_s = call_timeout_s
        self._max_line_bytes = max_line_bytes
        self._proc: subprocess.Popen[bytes] | None = None
        self._inbox: queue.Queue[_Item] = queue.Queue()
        self._reader: threading.Thread | None = None
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    @property
    def manifest(self) -> PluginManifest:
        """The validated manifest."""
        return self._manifest

    def start(self) -> None:
        """Spawn the server and run the `initialize` handshake."""
        if self.health():
            return
        platform_kwargs: dict[str, object]
        if sys.platform == "win32":
            platform_kwargs = {
                "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP
                | subprocess.CREATE_NO_WINDOW
            }
        else:
            platform_kwargs = {"start_new_session": True}
        try:
            proc: subprocess.Popen[bytes] = subprocess.Popen(  # type: ignore[call-overload]  # platform kwargs
                self._argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                # stderr can echo secrets from the environment: not kept anywhere
                stderr=subprocess.DEVNULL,
                cwd=self._cwd,
                env=self._env,
                shell=False,
                **platform_kwargs,
            )
        except OSError as exc:
            raise McpError(f"cannot start MCP server: {type(exc).__name__}") from None
        self._proc = proc
        self._inbox = queue.Queue()
        self._reader = threading.Thread(target=self._read, args=(proc,), daemon=True)
        self._reader.start()
        params: dict[str, object] = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "tailorai", "version": "1"},
        }
        try:
            self._request("initialize", params)
            self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        except McpError:
            self.stop()
            raise

    def stop(self) -> None:
        """Kill the server's process tree."""
        proc, self._proc = self._proc, None
        if proc is None:
            return
        if proc.stdin is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass  # the server already closed its end
        _kill_tree(proc)
        if proc.stdout is not None:
            proc.stdout.close()
        if self._reader is not None:
            self._reader.join(5)

    def health(self) -> bool:
        """True while the server process runs."""
        return self._proc is not None and self._proc.poll() is None

    def list_tools(self) -> builtins.list[ToolSpec]:
        """The server's tools (`tools/list`)."""
        # shortcut: reads the first page only (no `nextCursor`); upgrade for servers
        # with paginated tool lists.
        result = self._request("tools/list", {})
        tools = result.get("tools")
        if not isinstance(tools, list):
            raise McpError("invalid tools/list result")
        specs: list[ToolSpec] = []
        for tool in tools:
            if not isinstance(tool, dict) or not isinstance(tool.get("name"), str):
                raise McpError("invalid tool in tools/list result")
            description = tool.get("description")
            schema = tool.get("inputSchema")
            specs.append(
                ToolSpec(
                    name=tool["name"],
                    description=description if isinstance(description, str) else "",
                    input_schema=schema if isinstance(schema, dict) else {},
                )
            )
        return specs

    def call_tool(self, name: str, args: Mapping[str, object]) -> ToolResult:
        """Run one tool (`tools/call`); text content items are joined."""
        result = self._request("tools/call", {"name": name, "arguments": dict(args)})
        content = result.get("content")
        if not isinstance(content, list):
            raise McpError("invalid tools/call result")
        text = "\n".join(
            item["text"]
            for item in content
            if isinstance(item, dict)
            and item.get("type") == "text"
            and isinstance(item.get("text"), str)
        )
        if result.get("isError") is True:
            return ToolResult(ok=False, content=text, error="tool_error")
        return ToolResult(ok=True, content=text)

    def _push(self, item: _Item) -> None:
        """Queue an incoming message; the oldest are dropped beyond `MAX_INBOX`."""
        self._inbox.put(item)
        while self._inbox.qsize() > MAX_INBOX:
            try:
                self._inbox.get_nowait()
            except queue.Empty:
                break

    def _read(self, proc: "subprocess.Popen[bytes]") -> None:
        assert proc.stdout is not None  # piped in start
        try:
            for raw in _read_lines(proc.stdout, self._max_line_bytes):
                message = self._parse(raw)
                self._push(message)
                if isinstance(message, _Failure):
                    return
        except (OSError, ValueError):
            pass  # the pipe was closed by stop()
        self._inbox.put(_Failure("MCP server exited"))

    @staticmethod
    def _parse(raw: bytes | None) -> _Item:
        if raw is None:
            return _Failure("invalid line from MCP server: over the size limit")
        try:
            message = json.loads(raw)
        except (ValueError, RecursionError):  # deep nesting must not kill the reader
            return _Failure("invalid JSON from MCP server")
        if not isinstance(message, dict):
            return _Failure("invalid JSON-RPC message from MCP server")
        return message

    def _send(self, message: Mapping[str, object]) -> None:
        proc = self._proc
        if proc is None or proc.stdin is None:
            raise McpError("MCP server is not started")
        try:
            proc.stdin.write(json.dumps(message).encode() + b"\n")
            proc.stdin.flush()
        except OSError:
            self.stop()
            raise McpError("MCP server exited") from None

    def _request(self, method: str, params: Mapping[str, object]) -> dict[str, object]:
        with self._lock:
            request_id = next(self._ids)
            message = {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": method,
                "params": params,
            }
            self._send(message)
            deadline = time.monotonic() + self._timeout_s
            while True:
                try:
                    item = self._inbox.get(
                        timeout=max(0.0, deadline - time.monotonic())
                    )
                except queue.Empty:
                    self.stop()
                    raise McpError(f"timeout waiting for {method}") from None
                if isinstance(item, _Failure):
                    self.stop()
                    raise McpError(item.reason)
                if item.get("id") != request_id:
                    continue  # notifications and server requests are not served
                return self._result(method, item)

    @staticmethod
    def _result(method: str, item: Mapping[str, object]) -> dict[str, object]:
        error = item.get("error")
        if error is not None:
            code = error.get("code") if isinstance(error, dict) else None
            raise McpError(f"{method} failed with code {code}")
        result = item.get("result")
        if not isinstance(result, dict):
            raise McpError(f"invalid {method} result")
        return result
