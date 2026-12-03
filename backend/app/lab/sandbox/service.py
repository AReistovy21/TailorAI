"""Ephemeral container sandbox for model-written code (decision D3)."""

from __future__ import annotations

import math
import re
import secrets
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Literal, Protocol

from app.core.errors import ServiceUnavailableError
from app.lab.downloads.paths import UnsafePathError, _inside, _is_device_name

type ContainerRuntime = Literal["docker", "podman"]
type WhichFn = Callable[[str], str | None]
type SubprocessRunner = Callable[[Sequence[str], float, int], "ProcessOutput"]

CONTAINER_WORKDIR: str = "/work"
NON_ROOT_USER: str = "65534:65534"
PROBE_TIMEOUT_S: float = 5.0
CLEANUP_TIMEOUT_S: float = 5.0
PROBE_MAX_BYTES: int = 4096
_READ_CHUNK_BYTES: int = 4096

_IMAGE_RE: re.Pattern[str] = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@-]*$")
_CONTAINER_NAME_RE: re.Pattern[str] = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_FORBIDDEN_PART_CHARS: tuple[str, ...] = (",", ":", "\0", "\r", "\n")


@dataclass(frozen=True)
class SandboxLimits:
    """Resource and safety limits enforced on one sandboxed execution."""

    timeout_s: float = 30.0
    cpus: float = 1.0
    memory_mb: int = 512
    pids: int = 64
    max_output_bytes: int = 65_536
    tmpfs_mb: int = 64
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


@dataclass(frozen=True)
class SandboxResult:
    """Captured outcome of one sandboxed command."""

    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool


@dataclass(frozen=True)
class SandboxStatus:
    """Availability of the D3 container sandbox on a machine."""

    available: bool
    runtime: ContainerRuntime | None
    image_present: bool
    reason: str | None


@dataclass(frozen=True)
class ProcessOutput:
    """Raw output of a bounded subprocess invocation."""

    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool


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
    for part in resolved.relative_to(root).parts:
        if any(ch in part for ch in _FORBIDDEN_PART_CHARS) or _is_device_name(part):
            raise UnsafePathError("workdir contains an unsafe path component")
    return resolved


def build_run_args(
    runtime: ContainerRuntime | None,
    image: str,
    container_name: str,
    argv: Sequence[str],
    workdir: Path,
    data_dir: Path,
    limits: SandboxLimits,
) -> list[str]:
    """Build the Docker/Podman argument list enforcing every decision-D3 guard."""
    if runtime is None:
        raise ServiceUnavailableError(
            "sandbox_unavailable",
            "No container runtime (Docker or Podman) is available.",
        )
    if not _IMAGE_RE.fullmatch(image):
        raise ValueError("sandbox image name is invalid")
    if not _CONTAINER_NAME_RE.fullmatch(container_name):
        raise ValueError("sandbox container name is invalid")
    if not argv or any("\0" in arg for arg in argv):
        raise ValueError("sandbox command argv must be non-empty and contain no NUL")

    resolved_workdir = validate_workdir(data_dir, workdir)
    mount = f"type=bind,source={resolved_workdir},target={CONTAINER_WORKDIR}"
    if not limits.writable:
        mount += ",readonly"

    return [
        runtime,
        "run",
        "--rm",
        "--name",
        container_name,
        "--pull",
        "never",
        "--network",
        "none",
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
        image,
        *argv,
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
    t_out = threading.Thread(
        target=_drain_capped,
        args=(proc.stdout, max_output_bytes, stdout_buf),
        daemon=True,
    )
    t_err = threading.Thread(
        target=_drain_capped,
        args=(proc.stderr, max_output_bytes, stderr_buf),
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
    return ProcessOutput(
        exit_code=exit_code,
        stdout=stdout_buf.decode("utf-8", errors="replace"),
        stderr=stderr_buf.decode("utf-8", errors="replace"),
        timed_out=timed_out,
    )


class ContainerSandbox:
    """Docker/Podman adapter implementing the D3 ephemeral container sandbox."""

    def __init__(
        self,
        data_dir: Path,
        image: str,
        which: WhichFn | None = None,
        runner: SubprocessRunner | None = None,
    ) -> None:
        self._data_dir = data_dir
        self._image = image
        self._which: WhichFn = which if which is not None else shutil.which
        self._runner: SubprocessRunner = (
            runner if runner is not None else run_bounded_subprocess
        )

    def _detect_runtime(self) -> ContainerRuntime | None:
        candidates: tuple[ContainerRuntime, ...] = ("docker", "podman")
        for candidate in candidates:
            if self._which(candidate) is None:
                continue
            try:
                probe = self._runner(
                    [candidate, "info"], PROBE_TIMEOUT_S, PROBE_MAX_BYTES
                )
            except OSError:
                continue
            if probe.exit_code == 0 and not probe.timed_out:
                return candidate
        return None

    def _image_present(self, runtime: ContainerRuntime) -> bool:
        try:
            probe = self._runner(
                [runtime, "image", "inspect", self._image],
                PROBE_TIMEOUT_S,
                PROBE_MAX_BYTES,
            )
        except OSError:
            return False
        return probe.exit_code == 0 and not probe.timed_out

    def status(self) -> SandboxStatus:
        """Probe the local container runtime and whether the configured image exists."""
        runtime = self._detect_runtime()
        if runtime is None:
            return SandboxStatus(
                available=False,
                runtime=None,
                image_present=False,
                reason="No container runtime (Docker or Podman) is available.",
            )
        if not self._image_present(runtime):
            return SandboxStatus(
                available=False,
                runtime=runtime,
                image_present=False,
                reason=f"Sandbox image '{self._image}' is not present locally.",
            )
        return SandboxStatus(
            available=True,
            runtime=runtime,
            image_present=True,
            reason=None,
        )

    def run(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits | None = None,
    ) -> SandboxResult:
        """Execute `argv` inside an isolated ephemeral container; no fallback."""
        active_limits = limits if limits is not None else SandboxLimits()
        resolved_workdir = validate_workdir(self._data_dir, workdir)
        if not resolved_workdir.is_dir():
            raise UnsafePathError(
                "workdir must be an existing directory inside data_dir"
            )

        runtime = self._detect_runtime()
        if runtime is None:
            raise ServiceUnavailableError(
                "sandbox_unavailable",
                "No container runtime (Docker or Podman) is available.",
            )
        if not self._image_present(runtime):
            raise ServiceUnavailableError(
                "sandbox_image_missing",
                f"Sandbox image '{self._image}' is not present locally.",
            )

        container_name = f"tailor-sbx-{secrets.token_hex(8)}"
        cmd = build_run_args(
            runtime=runtime,
            image=self._image,
            container_name=container_name,
            argv=argv,
            workdir=resolved_workdir,
            data_dir=self._data_dir,
            limits=active_limits,
        )
        out = self._runner(cmd, active_limits.timeout_s, active_limits.max_output_bytes)
        if out.timed_out:
            self._force_stop(runtime, container_name)

        return SandboxResult(
            exit_code=out.exit_code,
            stdout=out.stdout,
            stderr=out.stderr,
            timed_out=out.timed_out,
        )

    def _force_stop(self, runtime: ContainerRuntime, container_name: str) -> None:
        """Kill and remove a timed-out container in the daemon."""
        for action in (["kill", container_name], ["rm", "-f", container_name]):
            try:
                self._runner([runtime, *action], CLEANUP_TIMEOUT_S, PROBE_MAX_BYTES)
            except OSError:
                continue
