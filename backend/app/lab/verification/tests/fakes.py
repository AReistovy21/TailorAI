"""Test doubles for P7.2: a sandbox that records its calls."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from app.lab.sandbox.service import SandboxLimits, SandboxResult, SandboxStatus

OK = SandboxResult(exit_code=0, stdout="", stderr="", timed_out=False, truncated=False)


@dataclass
class Call:
    argv: list[str]
    workdir: Path
    limits: SandboxLimits | None
    code_seen: str


@dataclass
class FakeSandbox:
    """Answers `run` from `results` (by argv[0]), records what it was given."""

    results: dict[str, SandboxResult] = field(default_factory=dict)
    available: bool = True
    calls: list[Call] = field(default_factory=list)
    during_run: Callable[[Path], None] | None = None

    def run(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits | None = None,
    ) -> SandboxResult:
        code = (workdir / "main.py").read_text(encoding="utf-8")
        self.calls.append(Call(list(argv), workdir, limits, code))
        if self.during_run is not None:
            self.during_run(workdir)
        return self.results.get(argv[0], OK)

    def status(self) -> SandboxStatus:
        return SandboxStatus(
            available=self.available,
            runtime="docker" if self.available else None,
            image_present=self.available,
            rootless=False,
            reason=None if self.available else "No container runtime is available.",
        )
