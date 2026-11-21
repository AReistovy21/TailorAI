"""Child processes of the engines: free port, launch with logs, health, clean stop."""

import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from app.lab.engines.manager.errors import EngineStartError

LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}
_POLL_SECONDS = 0.25
_REQUEST_TIMEOUT = 2.0


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(  # type: ignore[no-untyped-def]  # signature of the stdlib hook
        self, req, fp, code, msg, headers, newurl
    ):
        return None  # the engine may not send us to another URL


_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirects())


def free_port() -> int:
    """A TCP port nobody listens on, on the loopback interface."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


class Process(Protocol):
    def is_alive(self) -> bool: ...

    def stop(self, grace: float = 5.0) -> None: ...


class ManagedProcess:
    def __init__(self, popen: "subprocess.Popen[str]") -> None:
        self._popen = popen

    def is_alive(self) -> bool:
        return self._popen.poll() is None

    def stop(self, grace: float = 5.0) -> None:
        """SIGTERM, then SIGKILL after `grace` seconds (terminate/kill on Windows)."""
        if self.is_alive():
            self._signal(kill=False)
            try:
                self._popen.wait(grace)
            except subprocess.TimeoutExpired:
                self._signal(kill=True)
                self._popen.wait()
        if self._popen.stdout is not None:
            self._popen.stdout.close()

    def _signal(self, *, kill: bool) -> None:
        try:
            if sys.platform == "win32":
                self._popen.kill() if kill else self._popen.terminate()
            else:  # the whole group: an engine may have started helpers
                os.killpg(self._popen.pid, signal.SIGKILL if kill else signal.SIGTERM)
        except (ProcessLookupError, PermissionError, OSError):
            return  # it ended between the check and the signal


def _spawn(argv: Sequence[str]) -> "subprocess.Popen[str]":
    common: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if sys.platform == "win32":
        common["creationflags"] = (
            subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        )
    else:
        common["start_new_session"] = True  # so stop() can signal the whole group
    popen: subprocess.Popen[str] = subprocess.Popen(list(argv), **common)  # noqa: S603  # list, no shell
    return popen


def launch(argv: Sequence[str], log: Callable[[str], None]) -> ManagedProcess:
    """Start `argv` (a list, never a shell string); its output goes to `log`."""
    try:
        popen = _spawn(argv)
    except OSError:
        raise EngineStartError("The engine could not be started.") from None
    threading.Thread(target=_pump, args=(popen, log), daemon=True).start()
    return ManagedProcess(popen)


def _pump(popen: "subprocess.Popen[str]", log: Callable[[str], None]) -> None:
    if popen.stdout is None:
        return
    try:
        for line in popen.stdout:
            try:
                log(line.rstrip("\r\n"))
            except Exception:  # noqa: BLE001, S112  # a failing log must not stop reading
                continue  # an unread pipe fills up and freezes the engine
    except (ValueError, OSError):
        return  # the pipe was closed by stop()


def _status(url: str) -> int | None:
    try:
        with _NO_PROXY.open(url, timeout=_REQUEST_TIMEOUT) as response:  # noqa: S310  # loopback only, checked
            return int(response.status)
    except (urllib.error.URLError, OSError, ValueError):
        return None


def wait_healthy(
    url: str,
    process: Process,
    timeout: float = 300.0,
    should_stop: Callable[[], bool] = lambda: False,
) -> None:
    """Poll `url` until it answers 200; stop the process and raise if it does not."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in LOOPBACK_HOSTS:
        process.stop()
        raise EngineStartError("The health check must stay on this machine.")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if should_stop():
            process.stop()
            raise EngineStartError("The start was cancelled.")
        if not process.is_alive():
            raise EngineStartError("The engine stopped while starting.")
        if _status(url) == 200:
            return
        time.sleep(_POLL_SECONDS)
    process.stop()
    raise EngineStartError("The engine did not become ready in time.")
