"""What the manager needs of the operating system, in one replaceable object."""

import os
import platform
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

COMMAND_TIMEOUT_SECONDS = 3600.0


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str = ""
    stderr: str = ""


class CommandRunner(Protocol):
    def __call__(
        self, argv: Sequence[str], timeout: float | None = None
    ) -> CommandResult: ...


def run_command(argv: Sequence[str], timeout: float | None = None) -> CommandResult:
    """Run a tool with an argument list (never a shell string), capture output."""
    try:
        done = subprocess.run(  # noqa: S603  # argument list, no shell
            list(argv),
            capture_output=True,
            text=True,
            timeout=timeout or COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return CommandResult(127)
    return CommandResult(done.returncode, done.stdout, done.stderr)


def remove_mark_of_the_web(path: Path) -> None:
    """Delete the `Zone.Identifier` alternate data stream Windows adds to downloads."""
    try:
        os.remove(f"{path}:Zone.Identifier")
    except OSError:
        return  # no stream, or not NTFS: nothing to remove


@dataclass(frozen=True)
class Host:
    system: str  # "linux", "macos" or "windows"
    machine: str  # "x86_64" or "arm64"
    chmod: Callable[[Path, int], None]
    run: CommandRunner
    remove_ads: Callable[[Path], None]

    @property
    def platform_key(self) -> str:
        return f"{self.system}-{self.machine}"


def real_host() -> Host:
    system = {"Darwin": "macos", "Windows": "windows"}.get(platform.system(), "linux")
    machine = {"AMD64": "x86_64", "aarch64": "arm64"}.get(
        platform.machine(), platform.machine().lower()
    )
    return Host(
        system,
        machine,
        lambda p, mode: p.chmod(mode),
        run_command,
        remove_mark_of_the_web,
    )
