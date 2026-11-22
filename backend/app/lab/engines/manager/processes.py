"""Child processes of the engines: free port, launch with logs, health, clean stop."""

import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from typing import Protocol

from app.lab.engines.manager.errors import EngineStartError
from app.lab.engines.process import ProcessTree, free_port, pump

__all__ = ["ManagedProcess", "Process", "free_port", "launch", "wait_healthy"]

LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}
_POLL_SECONDS = 0.25
_REQUEST_TIMEOUT = 2.0


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(  # type: ignore[no-untyped-def]  # signature of the stdlib hook
        self, req, fp, code, msg, headers, newurl
    ):
        return None  # the engine may not send us to another URL


_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirects())


class Process(Protocol):
    def is_alive(self) -> bool: ...

    def stop(self, grace: float = 5.0) -> None: ...


class ManagedProcess:
    def __init__(self, tree: ProcessTree) -> None:
        self._tree = tree

    def is_alive(self) -> bool:
        return self._tree.process.poll() is None

    def stop(self, grace: float = 5.0) -> None:
        """End the engine and every process it started, also after it died."""
        self._tree.stop(grace)
        if self._tree.process.stdout is not None:
            self._tree.process.stdout.close()


def launch(argv: Sequence[str], log: Callable[[str], None]) -> ManagedProcess:
    """Start `argv` (a list, never a shell string); its output goes to `log`."""
    try:
        tree = ProcessTree(argv)
    except OSError:
        raise EngineStartError("The engine could not be started.") from None
    assert tree.process.stdout is not None  # set by stdout=PIPE
    threading.Thread(target=pump, args=(tree.process.stdout, log), daemon=True).start()
    return ManagedProcess(tree)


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
