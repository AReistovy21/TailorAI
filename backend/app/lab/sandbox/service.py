"""Ephemeral container sandbox for model-written code (decision D3).

Caller duties:
- A writable workdir (`SandboxLimits.writable=True`) must be a fresh directory
  dedicated to one run, never the parent of another run's workdir.
- Host code reading files back from a workdir must not follow symlinks: the
  sandboxed code can plant links pointing anywhere on the host.

The dead-container sweep compares deadlines with the wall clock (`time.time`);
a host clock moved far forward makes it remove live containers early.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Literal, Protocol

from app.core.errors import ServiceUnavailableError
from app.lab.downloads.paths import UnsafePathError, _inside, _is_device_name

type ContainerRuntime = Literal["docker", "podman"]
type WhichFn = Callable[[str], str | None]
type SubprocessRunner = Callable[[Sequence[str], float, int], "ProcessOutput"]
type Clock = Callable[[], float]

logger = logging.getLogger(__name__)

CONTAINER_WORKDIR: str = "/work"


def _container_user() -> str:
    """The uid the sandbox runs as, never root.

    On Linux the mounted work folder belongs to the app user, so the container
    needs that uid to write in it; on Windows Docker maps the files and
    `nobody` is enough. On macOS the host uid is used too, still not root.
    """
    if sys.platform == "win32" or os.getuid() == 0:
        return "65534:65534"
    return f"{os.getuid()}:{os.getgid()}"


NON_ROOT_USER: str = _container_user()
PROBE_TIMEOUT_S: float = 5.0
CLEANUP_TIMEOUT_S: float = 5.0
PROBE_MAX_BYTES: int = 4096
_READ_CHUNK_BYTES: int = 4096
STATUS_CACHE_S: float = 30.0
CANCEL_POLL_S: float = 1.0
# A timed-out run kills its own container right after the deadline; the sweep
# waits this long more so it never races a live run of another process.
SWEEP_GRACE_S: float = 60.0
SANDBOX_LABEL: str = "tailorai.sandbox=1"
RUN_LABEL_KEY: str = "tailorai.sandbox.run"
_INFO_FORMAT: dict[ContainerRuntime, str] = {
    "docker": "{{json .SecurityOptions}}",
    "podman": "{{.Host.Security.Rootless}}",
}

_IMAGE_RE: re.Pattern[str] = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@-]*$")
_CONTAINER_NAME_RE: re.Pattern[str] = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_RUN_ID_RE: re.Pattern[str] = re.compile(r"^[0-9a-f]{16}$")
_IMAGE_ID_RE: re.Pattern[str] = re.compile(r"^(sha256:)?[0-9a-f]{64}$")
_SANDBOX_NAME_RE: re.Pattern[str] = re.compile(r"^tailor-sbx-(\d+)-[0-9a-f]{16}$")
_ENV_NAME_RE: re.Pattern[str] = re.compile(r"^[A-Z][A-Z0-9_]*$")
_FORBIDDEN_PART_CHARS: tuple[str, ...] = (":",)
# `--mount` is parsed as CSV: a comma or quote anywhere in the source path
# (data dir included) would add mount options.
_MOUNT_UNSAFE_CHARS: tuple[str, ...] = (",", '"', "\0", "\r", "\n")


@dataclass(frozen=True)
class SandboxLimits:
    """Resource and safety limits enforced on one sandboxed execution."""

    timeout_s: float = 30.0
    cpus: float = 1.0
    memory_mb: int = 512
    pids: int = 64
    max_output_bytes: int = 65_536
    tmpfs_mb: int = 64
    open_files: int = 256
    file_size_mb: int = 64
    writable: bool = False

    def __post_init__(self) -> None:
        if not math.isfinite(self.timeout_s) or self.timeout_s <= 0:
            raise ValueError("timeout_s must be a finite positive number")
        if not math.isfinite(self.cpus) or self.cpus <= 0:
            raise ValueError("cpus must be a finite positive number")
        if self.memory_mb <= 0:
            raise ValueError("memory_mb must be positive")
        if self.pids <= 0:
            raise ValueError("pids must be positive")
        if self.max_output_bytes <= 0:
            raise ValueError("max_output_bytes must be positive")
        if self.tmpfs_mb <= 0:
            raise ValueError("tmpfs_mb must be positive")
        if self.open_files <= 0:
            raise ValueError("open_files must be positive")
        if self.file_size_mb <= 0:
            raise ValueError("file_size_mb must be positive")


@dataclass(frozen=True)
class SandboxResult:
    """Captured outcome of one sandboxed command."""

    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool
    truncated: bool
    cancelled: bool = False


@dataclass(frozen=True)
class SandboxStatus:
    """Availability of the D3 container sandbox on a machine."""

    available: bool
    runtime: ContainerRuntime | None
    image_present: bool
    rootless: bool
    reason: str | None


@dataclass(frozen=True)
class StdioContainer:
    """A prepared container that talks over stdin/stdout; `argv` is not run yet."""

    argv: list[str]
    runtime: ContainerRuntime
    name: str


@dataclass(frozen=True)
class ProcessOutput:
    """Raw output of a bounded subprocess invocation."""

    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool
    truncated: bool = False


class Sandbox(Protocol):
    """Port for running untrusted commands inside an isolated sandbox."""

    def run(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits | None = None,
    ) -> SandboxResult:
        """Run `argv` with `workdir` mounted and enforce `limits`."""
        ...

    def status(self) -> SandboxStatus:
        """Report whether the sandbox runtime and configured image are ready."""
        ...


def validate_workdir(data_dir: Path, workdir: Path) -> Path:
    """Ensure `workdir` resolves strictly inside `data_dir` with safe path parts."""
    if "\0" in str(workdir):
        raise UnsafePathError("workdir contains a NUL byte")
    root = data_dir.resolve()
    resolved = _inside(root, workdir)
    if resolved == root:
        raise UnsafePathError("workdir cannot be the data directory itself")
    if any(ch in str(resolved) for ch in _MOUNT_UNSAFE_CHARS):
        raise UnsafePathError("workdir path contains a character unsafe in a mount")
    for part in resolved.relative_to(root).parts:
        if any(ch in part for ch in _FORBIDDEN_PART_CHARS) or _is_device_name(part):
            raise UnsafePathError("workdir contains an unsafe path component")
    return resolved


def build_run_args(
    runtime: ContainerRuntime | None,
    image: str,
    container_name: str,
    run_id: str,
    argv: Sequence[str],
    workdir: Path,
    data_dir: Path,
    limits: SandboxLimits,
    *,
    interactive: bool = False,
    env_names: Sequence[str] = (),
    network: bool = False,
) -> list[str]:
    """Build the Docker/Podman argument list enforcing every decision-D3 guard.

    `interactive` keeps stdin open (`-i`); `env_names` are passed as `--env NAME`,
    so the runtime copies each value from its own environment: never in argv.
    `network` (owner decision, user MCP servers only) gives the container full
    internet access; every other run keeps `--network none`.
    """
    if runtime is None:
        raise ServiceUnavailableError(
            "sandbox_unavailable",
            "No container runtime (Docker or Podman) is available.",
        )
    if not _IMAGE_RE.fullmatch(image):
        raise ValueError("sandbox image name is invalid")
    if not _CONTAINER_NAME_RE.fullmatch(container_name):
        raise ValueError("sandbox container name is invalid")
    if not _RUN_ID_RE.fullmatch(run_id):
        raise ValueError("sandbox run id is invalid")
    if not argv or any("\0" in arg for arg in argv):
        raise ValueError("sandbox command argv must be non-empty and contain no NUL")
    # argv[0] becomes --entrypoint: empty would restore the image's own, `[` is
    # parsed as JSON by Podman, `-` would read as a flag.
    if not argv[0] or argv[0][0] in "[-":
        raise ValueError("sandbox command executable is invalid")
    if not all(_ENV_NAME_RE.fullmatch(name) for name in env_names):
        raise ValueError("sandbox env names are invalid")

    resolved_workdir = validate_workdir(data_dir, workdir)
    mount = f"type=bind,source={resolved_workdir},target={CONTAINER_WORKDIR}"
    if not limits.writable:
        mount += ",readonly"

    file_size = limits.file_size_mb * 1024 * 1024
    return [
        runtime,
        "run",
        *(["-i"] if interactive else []),
        "--rm",
        "--name",
        container_name,
        "--label",
        SANDBOX_LABEL,
        "--label",
        f"{RUN_LABEL_KEY}={run_id}",
        "--pull",
        "never",
        "--network",
        "bridge" if network else "none",
        # npx and pip need a writable home where the package bin may run; /tmp is
        # noexec and the root is read-only, so network runs get an exec tmpfs home
        *(
            [
                "--env",
                "HOME=/home/sbx",
                "--tmpfs",
                f"/home/sbx:rw,exec,nosuid,nodev,size={limits.tmpfs_mb}m",
            ]
            if network
            else []
        ),
        # the daemon's json-file log is uncapped; our own capture is the only copy
        "--log-driver",
        "none",
        "--ipc",
        "none",
        "--cgroupns",
        "private",
        "--read-only",
        "--tmpfs",
        f"/tmp:rw,noexec,nosuid,nodev,size={limits.tmpfs_mb}m",
        "--cpus",
        f"{limits.cpus:g}",
        "--memory",
        f"{limits.memory_mb}m",
        "--memory-swap",
        f"{limits.memory_mb}m",
        "--pids-limit",
        str(limits.pids),
        "--ulimit",
        f"nofile={limits.open_files}:{limits.open_files}",
        "--ulimit",
        f"fsize={file_size}:{file_size}",
        "--ulimit",
        "core=0:0",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--user",
        NON_ROOT_USER,
        "--mount",
        mount,
        "--workdir",
        CONTAINER_WORKDIR,
        *(arg for name in env_names for arg in ("--env", name)),
        "--entrypoint",
        argv[0],
        image,
        *argv[1:],
    ]


def _drain_capped(stream: IO[bytes], limit: int, out: bytearray) -> None:
    """Read `stream` to EOF, keeping at most `limit` bytes in `out`."""
    try:
        while chunk := stream.read(_READ_CHUNK_BYTES):
            remaining = limit - len(out)
            if remaining > 0:
                out.extend(chunk[:remaining])
    except (OSError, ValueError):
        return
    finally:
        try:
            stream.close()
        except OSError:
            pass


def run_bounded_subprocess(
    argv: Sequence[str],
    timeout_s: float,
    max_output_bytes: int,
) -> ProcessOutput:
    """Run `argv` without a shell, capping output bytes and enforcing `timeout_s`."""
    platform_kwargs: dict[str, object]
    if sys.platform == "win32":
        platform_kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW}
    else:
        platform_kwargs = {"start_new_session": True}

    proc: subprocess.Popen[bytes] = subprocess.Popen(  # type: ignore[call-overload]  # platform kwargs
        list(argv),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        **platform_kwargs,
    )
    assert proc.stdout is not None and proc.stderr is not None  # pipes requested above

    stdout_buf = bytearray()
    stderr_buf = bytearray()
    # keep one byte past the cap so a truncation can be told apart from a fit
    t_out = threading.Thread(
        target=_drain_capped,
        args=(proc.stdout, max_output_bytes + 1, stdout_buf),
        daemon=True,
    )
    t_err = threading.Thread(
        target=_drain_capped,
        args=(proc.stderr, max_output_bytes + 1, stderr_buf),
        daemon=True,
    )
    t_out.start()
    t_err.start()

    timed_out = False
    try:
        proc.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        try:
            proc.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            pass

    t_out.join(timeout=2.0)
    t_err.join(timeout=2.0)

    exit_code = -1 if timed_out or proc.returncode is None else proc.returncode
    truncated = max(len(stdout_buf), len(stderr_buf)) > max_output_bytes
    return ProcessOutput(
        exit_code=exit_code,
        stdout=stdout_buf[:max_output_bytes].decode("utf-8", errors="replace"),
        stderr=stderr_buf[:max_output_bytes].decode("utf-8", errors="replace"),
        timed_out=timed_out,
        truncated=truncated,
    )


def _parse_rootless(runtime: ContainerRuntime, info_stdout: str) -> bool:
    """Read rootless mode from the runtime's `info` output; unknown means False."""
    if runtime == "podman":
        return info_stdout.strip() == "true"
    try:
        options: object = json.loads(info_stdout)
    except ValueError:
        return False
    return isinstance(options, list) and "name=rootless" in options


class ContainerSandbox:
    """Docker/Podman adapter implementing the D3 ephemeral container sandbox."""

    def __init__(
        self,
        data_dir: Path,
        image: str,
        which: WhichFn | None = None,
        runner: SubprocessRunner | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._data_dir = data_dir
        self._image = image
        self._which: WhichFn = which if which is not None else shutil.which
        self._runner: SubprocessRunner = (
            runner if runner is not None else run_bounded_subprocess
        )
        # wall clock: container deadlines must compare across app processes
        self._clock: Clock = clock if clock is not None else time.time
        self._status_cache: tuple[float, SandboxStatus] | None = None

    def _detect_runtime(self) -> tuple[ContainerRuntime, bool] | None:
        """Return the first reachable runtime and whether it runs rootless."""
        candidates: tuple[ContainerRuntime, ...] = ("docker", "podman")
        for candidate in candidates:
            if self._which(candidate) is None:
                continue
            try:
                probe = self._runner(
                    [candidate, "info", "--format", _INFO_FORMAT[candidate]],
                    PROBE_TIMEOUT_S,
                    PROBE_MAX_BYTES,
                )
            except OSError:
                continue
            if probe.exit_code == 0 and not probe.timed_out:
                return candidate, _parse_rootless(candidate, probe.stdout)
        return None

    def _image_id(self, runtime: ContainerRuntime) -> str | None:
        """Resolve the configured image tag to its immutable local ID."""
        try:
            probe = self._runner(
                [runtime, "image", "inspect", "--format", "{{.Id}}", self._image],
                PROBE_TIMEOUT_S,
                PROBE_MAX_BYTES,
            )
        except OSError:
            return None
        image_id = probe.stdout.strip()
        if probe.exit_code != 0 or probe.timed_out:
            return None
        return image_id if _IMAGE_ID_RE.fullmatch(image_id) else None

    def status(self) -> SandboxStatus:
        """Report runtime, image and rootless mode, cached for `STATUS_CACHE_S`."""
        now = self._clock()
        cached = self._status_cache
        if cached is not None and 0 <= now - cached[0] < STATUS_CACHE_S:
            return cached[1]
        status = self._probe_status()
        self._status_cache = (now, status)
        return status

    def _probe_status(self) -> SandboxStatus:
        detected = self._detect_runtime()
        if detected is None:
            return SandboxStatus(
                available=False,
                runtime=None,
                image_present=False,
                rootless=False,
                reason="No container runtime (Docker or Podman) is available.",
            )
        runtime, rootless = detected
        # containers left by a crashed app process go away even if no run follows
        self._sweep_dead_containers(runtime)
        if self._image_id(runtime) is None:
            return SandboxStatus(
                available=False,
                runtime=runtime,
                image_present=False,
                rootless=rootless,
                reason=f"Sandbox image '{self._image}' is not present locally.",
            )
        return SandboxStatus(
            available=True,
            runtime=runtime,
            image_present=True,
            rootless=rootless,
            reason=None,
        )

    def _prepare(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits,
        *,
        interactive: bool = False,
        env_names: Sequence[str] = (),
        network: bool = False,
    ) -> StdioContainer:
        """Check workdir, runtime and image, then build the container command."""
        resolved_workdir = validate_workdir(self._data_dir, workdir)
        if not resolved_workdir.is_dir():
            raise UnsafePathError(
                "workdir must be an existing directory inside data_dir"
            )

        detected = self._detect_runtime()
        if detected is None:
            raise ServiceUnavailableError(
                "sandbox_unavailable",
                "No container runtime (Docker or Podman) is available.",
            )
        runtime = detected[0]  # a rootful runtime still runs (owner, option A)
        image_id = self._image_id(runtime)
        if image_id is None:
            raise ServiceUnavailableError(
                "sandbox_image_missing",
                f"Sandbox image '{self._image}' is not present locally.",
            )
        self._sweep_dead_containers(runtime)

        run_id = secrets.token_hex(8)
        deadline = math.ceil(self._clock() + limits.timeout_s)
        container_name = f"tailor-sbx-{deadline}-{run_id}"
        cmd = build_run_args(
            runtime=runtime,
            image=image_id,
            container_name=container_name,
            run_id=run_id,
            argv=argv,
            workdir=resolved_workdir,
            data_dir=self._data_dir,
            limits=limits,
            interactive=interactive,
            env_names=env_names,
            network=network,
        )
        return StdioContainer(argv=cmd, runtime=runtime, name=container_name)

    def stdio_container(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits,
        env_names: Sequence[str],
        network: bool = False,
    ) -> StdioContainer:
        """The command of a container that keeps stdin open, for a long-lived
        stdio server; the caller spawns it and must call `kill` when done.

        `limits.timeout_s` is the container's lifetime: the dead-container sweep
        removes it after that, and the caller must stop it by then.
        """
        return self._prepare(
            argv,
            workdir,
            limits,
            interactive=True,
            env_names=env_names,
            network=network,
        )

    def remove_all(self) -> None:
        """Remove every labelled sandbox container (at app start: anything left
        is an orphan of a crashed process); never raises."""
        runtimes: tuple[ContainerRuntime, ...] = ("docker", "podman")
        for runtime in runtimes:
            if self._which(runtime) is None:
                continue
            listing = [runtime, "ps", "-a", "--filter", f"label={SANDBOX_LABEL}", "-q"]
            try:
                out = self._runner(listing, CLEANUP_TIMEOUT_S, PROBE_MAX_BYTES)
                ids = out.stdout.split()
                if out.exit_code != 0 or out.timed_out or not ids:
                    continue
                self._runner(
                    [runtime, "rm", "-f", *ids], CLEANUP_TIMEOUT_S, PROBE_MAX_BYTES
                )
            except OSError as exc:
                logger.warning("sandbox cleanup failed: %s", type(exc).__name__)

    def kill(self, container: StdioContainer) -> None:
        """Kill and remove a container returned by `stdio_container`."""
        self._force_stop(container.runtime, container.name)

    def run(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits | None = None,
        should_cancel: Callable[[], bool] | None = None,
    ) -> SandboxResult:
        """Execute `argv` inside an isolated ephemeral container; no fallback.

        `should_cancel` is polled every `CANCEL_POLL_S` while the code runs; when
        it turns true the container is killed and the result has `cancelled=True`.
        """
        active_limits = limits if limits is not None else SandboxLimits()
        prepared = self._prepare(argv, workdir, active_limits)
        runtime, container_name, cmd = prepared.runtime, prepared.name, prepared.argv
        finished, cancelled = threading.Event(), threading.Event()
        watcher = None
        if should_cancel is not None:
            watcher = threading.Thread(
                target=self._watch_cancel,
                args=(should_cancel, finished, cancelled, runtime, container_name),
                daemon=True,
            )
            watcher.start()
        try:
            out = self._runner(
                cmd, active_limits.timeout_s, active_limits.max_output_bytes
            )
        finally:
            finished.set()
            if watcher is not None:
                watcher.join()
        if out.timed_out:
            self._force_stop(runtime, container_name)

        return SandboxResult(
            exit_code=out.exit_code,
            stdout=out.stdout,
            stderr=out.stderr,
            timed_out=out.timed_out,
            truncated=out.truncated,
            cancelled=cancelled.is_set(),
        )

    def _watch_cancel(
        self,
        should_cancel: Callable[[], bool],
        finished: threading.Event,
        cancelled: threading.Event,
        runtime: ContainerRuntime,
        container_name: str,
    ) -> None:
        """Poll `should_cancel`; once true, kill the container until the run ends."""
        while not finished.wait(CANCEL_POLL_S):
            if not cancelled.is_set():
                try:
                    if should_cancel():
                        cancelled.set()
                except Exception as exc:  # noqa: BLE001  # a failed check is not a cancel
                    logger.warning(
                        "sandbox cancel check failed: %s", type(exc).__name__
                    )
            # repeated: a kill sent before the container exists does nothing
            if cancelled.is_set():
                self._force_stop(runtime, container_name)

    def _sweep_dead_containers(self, runtime: ContainerRuntime) -> None:
        """Remove labelled sandbox containers whose run deadline has passed."""
        listing = [runtime, "ps", "-a", "--filter", f"label={SANDBOX_LABEL}"]
        try:
            out = self._runner(
                [*listing, "--format", "{{.Names}}"], CLEANUP_TIMEOUT_S, PROBE_MAX_BYTES
            )
        except OSError as exc:
            logger.warning("sandbox sweep could not list containers: %s", exc)
            return
        if out.exit_code != 0 or out.timed_out:
            logger.warning("sandbox sweep could not list containers")
            return
        horizon = self._clock() - SWEEP_GRACE_S
        dead = [
            name
            for name in out.stdout.split()
            if (match := _SANDBOX_NAME_RE.fullmatch(name))
            and int(match.group(1)) < horizon
        ]
        if not dead:
            return
        try:
            self._runner(
                [runtime, "rm", "-f", *dead], CLEANUP_TIMEOUT_S, PROBE_MAX_BYTES
            )
        except OSError as exc:
            logger.warning("sandbox sweep could not remove containers: %s", exc)

    def _force_stop(self, runtime: ContainerRuntime, container_name: str) -> None:
        """Kill and remove a timed-out container in the daemon."""
        for action in (["kill", container_name], ["rm", "-f", container_name]):
            try:
                self._runner([runtime, *action], CLEANUP_TIMEOUT_S, PROBE_MAX_BYTES)
            except OSError:
                continue
