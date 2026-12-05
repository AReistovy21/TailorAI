"""Adapter for DeepSeek Harness (`dsh headless --json`) run as a subprocess.

Pinned to one prerelease (the P8.2 spike report, kept outside the
repository): dsh announces breaking changes between prereleases, so a
different `--version` is refused, never tried.
Everything is an argument list (no shell), the environment is an explicit
allow-list, and the process tree is killed on timeout or cancel.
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

from app.core.settings import BACKEND_DIR
from app.lab.harness.events import read_lines
from app.lab.harness.runner_shim import FAILURE_PREFIX
from app.lab.sandbox.service import run_bounded_subprocess

PINNED_DSH_VERSION: str = "0.2.3-alpha.4"
VERSION_TIMEOUT_S: float = 10.0
VERSION_CACHE_S: float = 30.0
VERSION_MAX_CHARS: int = 100
# Between SIGTERM (the shim stops its container) and SIGKILL of the tree.
KILL_GRACE_S: float = 3.0
API_KEY_ENV: str = "LOCAL_API_KEY"
DUMMY_API_KEY: str = "dummy-not-a-key"
# `-I` ignores PYTHONPATH and the user site, so the backend dir is added here.
SHIM_CODE: str = (
    f"import sys; sys.path.insert(0, {str(BACKEND_DIR)!r}); "
    "from app.lab.harness.runner_shim import _cli; sys.exit(_cli())"
)
ROUTE: str = "local"
CONTEXT_WINDOW: int = 32768
MAX_TOKENS: int = 4096
# Row ids from `dsh headless --dump-config` of 0.2.3-alpha.4: file read/write/edit,
# glob/grep, JS workflows (code in the dsh process), skills read from disk.
HOST_SIDE_TOOLS: tuple[str, ...] = (
    "tool-fs",
    "tool-fs-search",
    "tool-workflow",
    "tool-skill",
    "remote-access",  # API for remote control of the session
    "mcp-resources",  # MCP servers configured from the work folder
)

type Clock = Callable[[], float]

logger = logging.getLogger(__name__)


def host_platform() -> str:
    """The host platform (`sys.platform`); one place so tests can replace it."""
    return sys.platform


def parse_command(command: str) -> list[str]:
    """Split the `DSH_COMMAND` setting into an argv list; it never reaches a shell."""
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
        raise ValueError("DSH_COMMAND is empty")
    # Windows runs .cmd/.bat through cmd.exe, which re-parses the task argument.
    if is_windows and parts[0].lower().endswith((".cmd", ".bat")):
        raise ValueError("DSH_COMMAND must not be a .cmd or .bat launcher on Windows")
    return parts


def shim_argv(data_dir: Path, workdir: Path, image: str) -> list[str]:
    """The `runnerCommand` dsh prefixes to every bash command of one run."""
    return [sys.executable, "-I", "-c", SHIM_CODE, str(data_dir), str(workdir), image]


def build_argv(patch_path: Path, task: str) -> list[str]:
    """Arguments after the dsh launcher; the task is one argument after `--`."""
    return [
        "headless",
        "--patch",
        str(patch_path),
        "--json",
        "--approval-policy",
        "never",
        "--permission-mode",
        "workspace-write",
        "--",
        task,
    ]


def build_env(run_home: Path, host_env: Mapping[str, str]) -> dict[str, str]:
    """The whole environment of dsh: an allow-list, none of the server's secrets."""
    env = {
        "PATH": host_env.get("PATH", ""),
        "HOME": str(run_home),
        "DSH_HOME": str(run_home / "dsh"),
        "DSH_TELEMETRY_MODE": "DISABLED",
        "DSH_TELEMETRY_DISABLED": "1",
        API_KEY_ENV: DUMMY_API_KEY,
    }
    if sys.platform == "win32" and "SYSTEMROOT" in host_env:
        env["SYSTEMROOT"] = host_env["SYSTEMROOT"]  # Python and Node need it to start
    return env


def build_patch(
    base_url: str, model: str, data_dir: Path, workdir: Path, image: str
) -> list[dict[str, object]]:
    """The dsh overlay: one route to the engine, the shim, the spike's hardening."""
    return [
        {
            "id": "llm-pi-ai",
            "config": {
                "providers": {
                    ROUTE: {
                        "displayName": "TailorAI engine",
                        "apiKeyEnv": API_KEY_ENV,
                        "api": "openai-completions",
                        "baseURL": base_url,
                        "models": [
                            {
                                "id": model,
                                "name": "TailorAI engine model",
                                "contextWindow": CONTEXT_WINDOW,
                                "maxTokens": MAX_TOKENS,
                                "reasoningEfforts": False,
                            }
                        ],
                        "compat": {
                            "supportsStore": False,
                            "supportsDeveloperRole": False,
                            "supportsUsageInStreaming": True,
                            "maxTokensField": "max_tokens",
                        },
                    }
                }
            },
        },
        {"id": "agent-default-model", "config": {"provider": ROUTE, "model": model}},
        {
            "id": "sandbox",
            "config": {
                "runnerCommand": shim_argv(data_dir, workdir, image),
                "runnerFailureSignatures": [FAILURE_PREFIX],
            },
        },
        {"id": "tool-web", "disabled": True},
        {"id": "web-deepseek-api", "disabled": True},
        {"id": "session-telemetry-otel", "disabled": True},
        {"id": "session-log-deepseek", "config": {"enabled": False}},
        # Host-side tools run in the dsh process, outside the container: off, so
        # bash in the container (only /work mounted) is the only way to touch files.
        *({"id": tool, "disabled": True} for tool in HOST_SIDE_TOOLS),
        # The shim speaks bwrap + bash; dsh would pick pwsh on win32 by default.
        {"id": "tool-pwsh", "disabled": True},
        {"id": "pwsh-sandbox", "disabled": True},
        {"id": "tool-bash", "disabled": False},
        {"id": "bash-sandbox", "disabled": False},
    ]


class HarnessProcess(Protocol):
    """A started harness run."""

    def lines(self) -> Iterator[bytes | None]:
        """Stdout lines until EOF; `None` for a line over the size limit."""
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
    """SIGTERM then SIGKILL to the process group (POSIX), taskkill /T (Windows)."""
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


class _DshProcess:
    def __init__(self, proc: "subprocess.Popen[bytes]") -> None:
        self._proc = proc
        self._lock = threading.Lock()

    def lines(self) -> Iterator[bytes | None]:
        assert self._proc.stdout is not None  # piped in DshRunner.start
        try:
            yield from read_lines(self._proc.stdout)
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
        self.cancel()  # also reaps children left behind by a finished dsh
        if self._proc.stdout is not None:
            self._proc.stdout.close()
        return self._proc.returncode


class DshRunner:
    """`HarnessRunner` that runs the dsh launcher given by `DSH_COMMAND`."""

    def __init__(self, command: str | None, clock: Clock = time.monotonic) -> None:
        self._argv: list[str] | None = None
        if command and command.strip():
            try:
                self._argv = parse_command(command)
            except ValueError as error:  # reported as harness_not_installed
                logger.warning("DSH_COMMAND refused: %s", error)
        self._clock = clock
        self._cache: tuple[float, str | None] | None = None

    def version(self) -> str | None:
        """`dsh --version`, cached for `VERSION_CACHE_S`."""
        now = self._clock()
        if self._cache is not None and 0 <= now - self._cache[0] < VERSION_CACHE_S:
            return self._cache[1]
        version = self._probe_version()
        self._cache = (now, version)
        return version

    def _probe_version(self) -> str | None:
        if self._argv is None:
            return None
        try:
            out = run_bounded_subprocess(
                [*self._argv, "--version"], VERSION_TIMEOUT_S, 4096
            )
        except OSError:
            return None
        lines = out.stdout.strip().splitlines()
        if out.exit_code != 0 or out.timed_out or not lines:
            return None
        return lines[0].strip()[:VERSION_MAX_CHARS]

    def start(
        self, args: Sequence[str], env: Mapping[str, str], cwd: Path
    ) -> HarnessProcess:
        """Spawn dsh without a shell, in its own process group."""
        if self._argv is None:
            raise FileNotFoundError("DSH_COMMAND is not set")
        platform_kwargs: dict[str, object]
        if sys.platform == "win32":
            platform_kwargs = {
                "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP
                | subprocess.CREATE_NO_WINDOW
            }
        else:
            platform_kwargs = {"start_new_session": True}
        proc: subprocess.Popen[bytes] = subprocess.Popen(  # type: ignore[call-overload]  # platform kwargs
            [*self._argv, *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            # dsh's stderr can echo the task or paths: not kept anywhere
            stderr=subprocess.DEVNULL,
            cwd=cwd,
            env=dict(env),
            shell=False,
            **platform_kwargs,
        )
        return _DshProcess(proc)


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
