"""Verification gates: syntax parsed on the host, lint and execute in the sandbox.

Model-written code is never run on the host: `SyntaxGate` only parses it, the other
gates hand it to the sandbox. `ExecuteGate` gives the sandbox `timeoutSeconds` plus
`START_UP_ALLOWANCE_S` (container start-up), and judges a run by the sandbox's own
`timed_out` flag, not by a host clock.
"""

import ast
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from app.lab.sandbox.service import CONTAINER_WORKDIR, SandboxLimits, SandboxResult

Language = Literal["python", "json"]
GateName = Literal["syntax", "lint", "execute"]

GATE_ORDER: tuple[GateName, ...] = ("syntax", "lint", "execute")
SANDBOX_GATES: frozenset[GateName] = frozenset({"lint", "execute"})
CODE_FILE = "main.py"
MAX_CODE_CHARS = 20000
START_UP_ALLOWANCE_S = 5
LINT_TIMEOUT_S = 30.0
# Kill from inside the container too, in case the app dies and never stops it.
BACKSTOP_S = 10
_CODE_PATH = f"{CONTAINER_WORKDIR}/{CODE_FILE}"
# The file mode is set by the host mount (0777 on Docker Desktop), not by the code.
_IGNORE = ("--extend-ignore", "EXE001,EXE002")


class CancellableSandbox(Protocol):
    """The sandbox port the gates need: a run that a cancel can stop."""

    def run(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits | None = None,
        should_cancel: Callable[[], bool] | None = None,
    ) -> SandboxResult: ...


@dataclass(frozen=True)
class GateContext:
    """What a gate checks: the code, already written to `workdir/CODE_FILE`."""

    language: Language
    code: str
    workdir: Path
    sandbox: CancellableSandbox
    timeout_seconds: int
    should_cancel: Callable[[], bool] | None = None


@dataclass(frozen=True)
class GateResult:
    """Outcome of one gate."""

    gate: GateName
    passed: bool
    message: str


class Gate(Protocol):
    """One check over a piece of code."""

    def check(self, ctx: GateContext) -> GateResult: ...


class SyntaxGate:
    """The text parses as Python or JSON; nothing is executed."""

    def check(self, ctx: GateContext) -> GateResult:
        if not ctx.code.strip():
            return GateResult("syntax", False, "The code is empty.")
        if len(ctx.code) > MAX_CODE_CHARS:
            return GateResult(
                "syntax", False, f"The code is longer than {MAX_CODE_CHARS} characters."
            )
        try:
            if ctx.language == "python":
                ast.parse(ctx.code)
            else:
                json.loads(ctx.code)
        except SyntaxError as error:
            return GateResult("syntax", False, f"line {error.lineno}: {error.msg}")
        except json.JSONDecodeError as error:
            return GateResult(
                "syntax",
                False,
                f"line {error.lineno} column {error.colno}: {error.msg}",
            )
        except (ValueError, RecursionError, MemoryError) as error:
            return GateResult("syntax", False, type(error).__name__)
        return GateResult("syntax", True, "ok")


class LintGate:
    """`ruff check` with its default rules, inside the sandbox."""

    def check(self, ctx: GateContext) -> GateResult:
        limits = SandboxLimits(timeout_s=LINT_TIMEOUT_S)
        argv = [
            "ruff",
            "check",
            "--no-cache",
            "--isolated",
            "--ignore-noqa",  # noqa comments in the model's code must not pass
            *_IGNORE,
            _CODE_PATH,
        ]
        result = ctx.sandbox.run(
            _backstopped(argv, limits), ctx.workdir, limits, ctx.should_cancel
        )
        return _judge("lint", result, limits)


class ExecuteGate:
    """`python main.py` inside the sandbox must exit with 0 in time."""

    def check(self, ctx: GateContext) -> GateResult:
        limits = SandboxLimits(timeout_s=ctx.timeout_seconds + START_UP_ALLOWANCE_S)
        argv = ["python", _CODE_PATH]
        result = ctx.sandbox.run(
            _backstopped(argv, limits), ctx.workdir, limits, ctx.should_cancel
        )
        return _judge("execute", result, limits)


def _backstopped(argv: list[str], limits: SandboxLimits) -> list[str]:
    """`argv` under coreutils `timeout`, killed `BACKSTOP_S` after the host limit."""
    return ["timeout", "-s", "KILL", f"{limits.timeout_s + BACKSTOP_S:g}", *argv]


def _judge(gate: GateName, result: SandboxResult, limits: SandboxLimits) -> GateResult:
    if result.cancelled:
        return GateResult(gate, False, "cancelled")
    notes = []
    if result.timed_out:
        notes.append(f"timed out after {limits.timeout_s:g} s")
    elif result.exit_code != 0:
        notes.append(f"exit code {result.exit_code}")
    if result.truncated:
        notes.append("output truncated")
    output = (result.stdout + result.stderr).strip()
    message = "\n".join([*notes, output]).strip() or "ok"
    return GateResult(gate, result.exit_code == 0 and not result.timed_out, message)


GATES: dict[GateName, Gate] = {
    "syntax": SyntaxGate(),
    "lint": LintGate(),
    "execute": ExecuteGate(),
}
