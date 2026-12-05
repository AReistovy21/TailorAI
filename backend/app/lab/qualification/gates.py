"""Deterministic gates of a qualification task, and the scores they give (P8.5).

Model-written code is never imported or run on the host: `syntax` only parses
it, `lint` and `tests` run in the D3 sandbox. From the work folder the gates read
only the solution and the test file, as plain files, never through a link. The
sandbox gets a fresh gate folder holding the solution and the SEED test file:
nothing else the model left there (a `conftest.py`, a planted module) is passed on.
No model ever judges a result.
"""

import ast
import hashlib
import os
import shutil
import stat
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from app.lab.qualification.suites import Task
from app.lab.sandbox.service import CONTAINER_WORKDIR, SandboxLimits, SandboxResult

GateName = Literal["syntax", "lint", "tests"]
GATE_NAMES: tuple[GateName, ...] = ("syntax", "lint", "tests")
MAX_FILE_BYTES = 64 * 1024
LINT_TIMEOUT_S = 30.0
TESTS_TIMEOUT_S = 60.0
# Kill from inside the container too, in case the app dies and never stops it.
BACKSTOP_S = 10
# Fresh per-task gate folders live here, under the data directory.
GATE_FOLDER = "qualifications"
# The file mode is set by the host mount (0777 on Docker Desktop), not by the code.
_IGNORE = ("--extend-ignore", "EXE001,EXE002")
_OPEN_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_NONBLOCK", 0)  # a planted FIFO must not block the read
    | getattr(os, "O_BINARY", 0)
)
# Our test runner: prints `<nonce> <tests run> <failures + errors + unexpected
# successes>`. `-c` puts the gate folder (/work) on sys.path.
RUNNER = (
    "import sys,unittest\n"
    "r=unittest.main(module='test_solution',argv=['t'],exit=False,verbosity=0).result\n"
    "print(sys.argv[1], r.testsRun, "
    "len(r.failures)+len(r.errors)+len(r.unexpectedSuccesses))"
)


class GateSandbox(Protocol):
    """The sandbox port the gates need: a run that a cancel can stop."""

    def run(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits | None = None,
        should_cancel: Callable[[], bool] | None = None,
    ) -> SandboxResult: ...


@dataclass(frozen=True)
class GateOutcome:
    name: GateName
    passed: bool


def task_score(gates: Sequence[GateOutcome], harness_completed: bool) -> float:
    """Passed gates / gates; 0 when the harness run did not end with `completed`."""
    if not harness_completed:
        return 0.0
    return sum(g.passed for g in gates) / len(GATE_NAMES)


def failed_gates() -> list[GateOutcome]:
    """The gates recorded for a task whose harness run failed: none passed."""
    return [GateOutcome(name, False) for name in GATE_NAMES]


def qualification_score(scores: Sequence[float | None]) -> float | None:
    """Mean of the task scores; None until every task has one."""
    if not scores or any(s is None for s in scores):
        return None
    return sum(s for s in scores if s is not None) / len(scores)


def read_plain_file(folder: Path, name: str, max_bytes: int) -> bytes | None:
    """`folder/name` if it is a regular file (not a link) of at most `max_bytes`."""
    path = folder / name
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return None  # link, folder, FIFO, device
        fd = os.open(path, _OPEN_FLAGS)
    except OSError:
        return None
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            return None  # swapped after the check
        data = f.read(max_bytes + 1)
    return data if len(data) <= max_bytes else None


def _parses(source: bytes) -> bool:
    try:
        ast.parse(source.decode("utf-8"))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False  # UnicodeDecodeError is a ValueError
    return True


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _backstopped(argv: Sequence[str], limits: SandboxLimits) -> list[str]:
    """`argv` under coreutils `timeout`, killed `BACKSTOP_S` after the host limit."""
    return ["timeout", "-s", "KILL", f"{limits.timeout_s + BACKSTOP_S:g}", *argv]


def _ran(result: SandboxResult) -> bool:
    return result.exit_code == 0 and not result.timed_out and not result.cancelled


def _lint(
    sandbox: GateSandbox,
    gate_dir: Path,
    task: Task,
    should_cancel: Callable[[], bool] | None,
) -> bool:
    limits = SandboxLimits(timeout_s=LINT_TIMEOUT_S)
    argv = [
        "ruff",
        "check",
        "--no-cache",
        "--isolated",
        "--ignore-noqa",  # noqa comments in the model's code must not pass
        *_IGNORE,
        f"{CONTAINER_WORKDIR}/{task.solution_file}",
    ]
    return _ran(
        sandbox.run(_backstopped(argv, limits), gate_dir, limits, should_cancel)
    )


def _tests(
    sandbox: GateSandbox,
    gate_dir: Path,
    task: Task,
    should_cancel: Callable[[], bool] | None,
) -> bool:
    """Exit code 0 and our runner's report line: the nonce, every test, no failure.

    The nonce is new per call, so code that never sees the runner's argv cannot
    print the line; unittest's own summary is not trusted.
    """
    nonce = uuid.uuid4().hex
    limits = SandboxLimits(timeout_s=TESTS_TIMEOUT_S)
    argv = ["python", "-c", RUNNER, nonce]
    result = sandbox.run(_backstopped(argv, limits), gate_dir, limits, should_cancel)
    expected = f"{nonce} {task.test_count} 0"
    return _ran(result) and expected in result.stdout.splitlines()


def run_task_gates(
    sandbox: GateSandbox,
    data_dir: Path,
    work: Path,
    task: Task,
    should_cancel: Callable[[], bool] | None = None,
) -> list[GateOutcome]:
    """Score the work folder the harness left: syntax, lint, tests, in this order.

    A solution that is missing, not a plain file or does not parse fails every
    gate without reaching the sandbox. The tests gate also fails when the test
    file differs from its seed (SHA-256), so editing the tests cannot pass them.
    """
    solution = read_plain_file(work, task.solution_file, MAX_FILE_BYTES)
    if solution is None or not _parses(solution):
        return failed_gates()
    seed_tests = task.seed_files[task.test_file]
    produced_tests = read_plain_file(work, task.test_file, MAX_FILE_BYTES)
    unchanged = produced_tests is not None and _sha256(produced_tests) == _sha256(
        seed_tests
    )
    gate_dir = data_dir / GATE_FOLDER / uuid.uuid4().hex
    gate_dir.mkdir(parents=True)
    try:
        # "xb": create only, in a fresh folder
        with (gate_dir / task.solution_file).open("xb") as f:
            f.write(solution)
        with (gate_dir / task.test_file).open("xb") as f:
            f.write(seed_tests)
        lint = _lint(sandbox, gate_dir, task, should_cancel)
        tests = unchanged and _tests(sandbox, gate_dir, task, should_cancel)
    finally:
        shutil.rmtree(gate_dir)  # removes links, never follows them
    return [
        GateOutcome("syntax", True),
        GateOutcome("lint", lint),
        GateOutcome("tests", tests),
    ]
