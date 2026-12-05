"""Test doubles for P7.2: a sandbox that records its calls."""

import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from app.lab.sandbox.service import SandboxLimits, SandboxResult, SandboxStatus

OK = SandboxResult(exit_code=0, stdout="", stderr="", timed_out=False, truncated=False)
CANCELLED = SandboxResult(
    exit_code=-1, stdout="", stderr="", timed_out=False, truncated=False, cancelled=True
)


@dataclass
class Call:
    argv: list[str]
    workdir: Path
    limits: SandboxLimits | None
    code_seen: str
    should_cancel: Callable[[], bool] | None = None

    @property
    def command(self) -> str:
        return command_of(self.argv)


def command_of(argv: Sequence[str]) -> str:
    """The tool run in the sandbox, past the `timeout -s KILL <n>` backstop."""
    return argv[4] if argv[0] == "timeout" else argv[0]


@dataclass
class FakeSandbox:
    """Answers `run` from `results` (by command), records what it was given.

    With `hold` set, `run` waits until `hold` is released or `should_cancel()`
    turns true (then it answers as the real sandbox does after a kill).
    """

    results: dict[str, SandboxResult] = field(default_factory=dict)
    available: bool = True
    calls: list[Call] = field(default_factory=list)
    during_run: Callable[[Path], None] | None = None
    hold: threading.Event | None = None

    def run(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits | None = None,
        should_cancel: Callable[[], bool] | None = None,
    ) -> SandboxResult:
        code = (workdir / "main.py").read_text(encoding="utf-8")
        self.calls.append(Call(list(argv), workdir, limits, code, should_cancel))
        if self.during_run is not None:
            self.during_run(workdir)
        deadline = time.monotonic() + 10
        while self.hold is not None and not self.hold.is_set():
            if should_cancel is not None and should_cancel():
                return CANCELLED
            if time.monotonic() > deadline:
                break
            time.sleep(0.05)
        return self.results.get(command_of(argv), OK)

    def status(self) -> SandboxStatus:
        return SandboxStatus(
            available=self.available,
            runtime="docker" if self.available else None,
            image_present=self.available,
            rootless=False,
            reason=None if self.available else "No container runtime is available.",
        )
