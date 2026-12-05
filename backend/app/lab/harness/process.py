"""The harness as a controlled subprocess: ports, spawn, kill of the tree, drive.

Everything is an argument list (no shell), the environment is whatever the
caller passes (an allow-list), and the process tree is killed on timeout or
cancel. The harness-specific parts (command line, events) live in `pi.py`.
"""

import logging
import os
import shlex
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.lab.harness.events import read_lines

# Between SIGTERM (the shim stops its container) and SIGKILL of the tree.
KILL_GRACE_S: float = 3.0

type Clock = Callable[[], float]
type LineTranslator = Callable[[bytes | None], list[bytes | None]]

logger = logging.getLogger(__name__)


def host_platform() -> str:
    """The host platform (`sys.platform`); one place so tests can replace it."""
    return sys.platform


def parse_command(command: str) -> list[str]:
    """Split the `PI_COMMAND` setting into an argv list; it never reaches a shell."""
    is_windows = host_platform() == "win32"
    if is_windows:
        # posix=False keeps backslashes of Windows paths; quotes are then dropped
        parts = [
            p[1:-1] if len(p) >= 2 and p[0] == p[-1] and p[0] in "\"'" else p
            for p in shlex.split(command, posix=False)
        ]
    else:
        parts = shlex.split(command)
    if not parts:
        raise ValueError("PI_COMMAND is empty")
    # Windows runs .cmd/.bat through cmd.exe, which re-parses the task argument.
    if is_windows and parts[0].lower().endswith((".cmd", ".bat")):
        raise ValueError("PI_COMMAND must not be a .cmd or .bat launcher on Windows")
    return parts


class HarnessProcess(Protocol):
    """A started harness run."""

    def lines(self) -> Iterator[bytes | None]:
        """Contract event lines until EOF; `None` for a line over the size limit."""
        ...

    def cancel(self) -> None:
        """Stop the run and every process it started."""
        ...

    def wait(self, timeout: float) -> int:
        """Exit code; the tree is killed if it has not exited within `timeout`."""
        ...


class HarnessRunner(Protocol):
    """Port for the harness binary."""

    def version(self) -> str | None:
        """The installed version, or None when not installed."""
        ...

    def start(
        self, args: Sequence[str], env: Mapping[str, str], cwd: Path
    ) -> HarnessProcess:
        """Start the harness with `args`; raises OSError when it cannot start."""
        ...


def _kill_tree(proc: "subprocess.Popen[bytes]") -> None:
    """SIGTERM then SIGKILL to the process group (POSIX), taskkill /T (Windows).

    shortcut: taskkill gives the runner shim no SIGTERM, so on Windows a container
    started by the shim outlives a cancel until its deadline and the sandbox sweep;
    upgrade when runs must stop their container at once on Windows.
    """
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


class _Process:
    def __init__(
        self, proc: "subprocess.Popen[bytes]", translate: LineTranslator
    ) -> None:
        self._proc = proc
        self._translate = translate
        self._lock = threading.Lock()

    def lines(self) -> Iterator[bytes | None]:
        assert self._proc.stdout is not None  # piped in start_process
        try:
            for raw in read_lines(self._proc.stdout):
                yield from self._translate(raw)
        except (OSError, ValueError):
            return  # the pipe was closed by a kill

    def cancel(self) -> None:
        with self._lock:
            _kill_tree(self._proc)

    def wait(self, timeout: float) -> int:
        try:
            self._proc.wait(timeout)
        except subprocess.TimeoutExpired:
            pass
        self.cancel()  # also reaps children left behind by a finished harness
        if self._proc.stdout is not None:
            self._proc.stdout.close()
        return self._proc.returncode


def start_process(
    argv: Sequence[str], env: Mapping[str, str], cwd: Path, translate: LineTranslator
) -> HarnessProcess:
    """Spawn `argv` without a shell, in its own process group; stdout translated."""
    platform_kwargs: dict[str, object]
    if sys.platform == "win32":
        platform_kwargs = {
            "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP
            | subprocess.CREATE_NO_WINDOW
        }
    else:
        platform_kwargs = {"start_new_session": True}
    proc: subprocess.Popen[bytes] = subprocess.Popen(  # type: ignore[call-overload]  # platform kwargs
        list(argv),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        # the harness's stderr can echo the task or paths: not kept anywhere
        stderr=subprocess.DEVNULL,
        cwd=cwd,
        env=dict(env),
        shell=False,
        **platform_kwargs,
    )
    return _Process(proc, translate)


@dataclass(frozen=True)
class DriveOutcome:
    """How a harness process ended."""

    exit_code: int
    timed_out: bool
    cancelled: bool


def drive(
    process: HarnessProcess,
    on_line: Callable[[bytes | None], None],
    timeout_s: float,
    should_cancel: Callable[[], bool],
    poll_s: float = 1.0,
) -> DriveOutcome:
    """Feed every stdout line to `on_line`; kill the tree on timeout or cancel."""
    finished = threading.Event()
    timed_out = threading.Event()
    cancelled = threading.Event()
    deadline = time.monotonic() + timeout_s

    def watch() -> None:
        while not finished.wait(max(0.0, min(poll_s, deadline - time.monotonic()))):
            if time.monotonic() >= deadline:
                timed_out.set()
                process.cancel()
                return
            try:
                if should_cancel():
                    cancelled.set()
                    process.cancel()
                    return
            except Exception as exc:  # noqa: BLE001  # a failed check is not a cancel
                logger.warning("harness cancel check failed: %s", type(exc).__name__)

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    try:
        for line in process.lines():
            on_line(line)
    except BaseException:
        process.cancel()
        raise
    finally:
        finished.set()
        watcher.join()
    exit_code = process.wait(KILL_GRACE_S)
    return DriveOutcome(exit_code, timed_out.is_set(), cancelled.is_set())
