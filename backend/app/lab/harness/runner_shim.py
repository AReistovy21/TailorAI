"""Runner shim the pi sandbox extension calls for every bash command: runs it in D3.

The extension runs
`[python, -I, -c, <code>, <data dir>, <work dir>, <image>, --, cmd...]`.
The first three values are written by the backend into the run's environment
(`TAILOR_SANDBOX_ARGV`, outside the work folder); the environment is never read,
and any extra arguments before `--` are ignored: the only folder mounted is the checked
`<data dir>/harness/<run uuid>/work` (or a project's `harness-projects/<uuid>/work`,
P12.3c), at `/work`. The command runs in
`ContainerSandbox` (no network, read-only root, no capabilities, limits,
timeout). `-I` keeps PYTHONPATH, the user site and the working folder off
`sys.path`.
"""

import re
import signal
import sys
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO

from app.core.errors import ServiceUnavailableError
from app.lab.downloads.paths import UnsafePathError
from app.lab.sandbox.service import ContainerSandbox, SandboxLimits
from app.lab.verification.gates import CancellableSandbox

COMMAND_TIMEOUT_S: float = 120.0
# Output starting with this prefix marks a runner failure (not the command's own).
FAILURE_PREFIX: str = "runner: "
EXIT_REFUSED: int = 125
EXIT_TIMED_OUT: int = 124
RUN_VALUES: int = 3  # data dir, work dir, image
_RUN_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

type SandboxFactory = Callable[[Path, str], CancellableSandbox]


def _never() -> bool:
    return False


def _refuse(err: TextIO, why: str) -> int:
    err.write(f"{FAILURE_PREFIX}{why}\n")
    return EXIT_REFUSED


def _is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def run_workdir(data_dir: Path, workdir: Path) -> Path | None:
    """`workdir` resolved if it is `<data dir>/<area>/<uuid>/work`.

    `<area>` is `harness` (a harness run) or `harness-projects` (a project, D13).
    """
    if not data_dir.is_absolute() or not workdir.is_absolute() or ".." in workdir.parts:
        return None
    if _is_link(workdir) or _is_link(workdir.parent):
        return None
    try:
        parts = workdir.resolve().relative_to(data_dir.resolve()).parts
    except (OSError, ValueError):
        return None
    is_run = (
        len(parts) == 3
        and parts[0] in ("harness", "harness-projects")
        and _RUN_ID.fullmatch(parts[1]) is not None
        and parts[2] == "work"
    )
    return workdir.resolve() if is_run and workdir.is_dir() else None


def main(
    argv: Sequence[str],
    make_sandbox: SandboxFactory,
    out: TextIO,
    err: TextIO,
    should_cancel: Callable[[], bool] = _never,
) -> int:
    """Run the command after `--` in the container; return its exit code."""
    if len(argv) < RUN_VALUES:
        return _refuse(err, "the harness run values are missing")
    data_dir, workdir, image = argv[:RUN_VALUES]
    rest = list(argv[RUN_VALUES:])
    if not image or image.startswith("-"):
        return _refuse(err, "the sandbox image is not valid")
    work = run_workdir(Path(data_dir), Path(workdir))
    if work is None:
        return _refuse(err, "the work folder is not a harness run folder")
    if "--" not in rest:
        return _refuse(err, "expected sandbox arguments, then -- and the command")
    command = rest[rest.index("--") + 1 :]
    if not command:
        return _refuse(err, "no command after --")
    limits = SandboxLimits(timeout_s=COMMAND_TIMEOUT_S, writable=True)
    try:
        result = make_sandbox(Path(data_dir), image).run(
            command, work, limits, should_cancel=should_cancel
        )
    except (ServiceUnavailableError, UnsafePathError, ValueError):
        return _refuse(err, "the sandbox refused to run the command")
    out.write(result.stdout)
    err.write(result.stderr)
    if result.truncated:
        err.write("[output truncated]\n")
    if result.timed_out:
        err.write("[command timed out]\n")
        return EXIT_TIMED_OUT
    return result.exit_code


def _cli() -> int:
    stop = threading.Event()
    # The backend sends SIGTERM before SIGKILL on cancel: stop the container too.
    signal.signal(signal.SIGTERM, lambda _sig, _frame: stop.set())
    return main(
        sys.argv[1:],  # with `python -c`, argv[0] is "-c"
        lambda data_dir, image: ContainerSandbox(data_dir, image),
        sys.stdout,
        sys.stderr,
        stop.is_set,
    )


if __name__ == "__main__":
    sys.exit(_cli())
