"""P7.2: `ContainerSandbox.run(should_cancel=...)` kills the container on cancel."""

import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from app.lab.sandbox.service import ContainerSandbox, ProcessOutput

IMAGE_ID = "sha256:" + "ab" * 32


@dataclass
class BlockingRunner:
    """`docker run` blocks until a `docker kill` of its container arrives."""

    calls: list[list[str]] = field(default_factory=list)
    killed: threading.Event = field(default_factory=threading.Event)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def __call__(
        self, argv: Sequence[str], timeout_s: float, max_output_bytes: int
    ) -> ProcessOutput:
        cmd = list(argv)
        with self.lock:
            self.calls.append(cmd)
        verb = cmd[1]
        if verb == "info":
            return ProcessOutput(0, "[]\n", "", False)
        if verb == "image":
            return ProcessOutput(0, IMAGE_ID + "\n", "", False)
        if verb == "ps":
            return ProcessOutput(0, "", "", False)
        if verb == "kill":
            self.killed.set()
            return ProcessOutput(0, "", "", False)
        if verb == "rm":
            return ProcessOutput(0, "", "", False)
        if self.killed.wait(timeout_s):
            return ProcessOutput(137, "", "", False)
        return ProcessOutput(-1, "", "", True)

    def verbs(self, verb: str) -> list[list[str]]:
        with self.lock:
            return [cmd for cmd in self.calls if cmd[1] == verb]


def _sandbox(tmp_path: Path, runner: BlockingRunner) -> tuple[ContainerSandbox, Path]:
    workdir = tmp_path / "run"
    workdir.mkdir()
    sandbox = ContainerSandbox(
        data_dir=tmp_path,
        image="tailorai-sandbox:latest",
        which=lambda name: "/usr/bin/docker" if name == "docker" else None,
        runner=runner,
    )
    return sandbox, workdir


def _container_name(runner: BlockingRunner) -> str:
    (run,) = [cmd for cmd in runner.calls if cmd[1] == "run"]
    return run[run.index("--name") + 1]


def test_run_given_should_cancel_turns_true_kills_and_removes_the_container(
    tmp_path: Path,
) -> None:
    runner = BlockingRunner()
    sandbox, workdir = _sandbox(tmp_path, runner)
    started = time.monotonic()

    result = sandbox.run(
        ["python", "/work/main.py"],
        workdir,
        should_cancel=lambda: time.monotonic() - started > 0.3,
    )

    assert result.cancelled
    assert not result.timed_out
    assert time.monotonic() - started < 3
    name = _container_name(runner)
    assert ["docker", "kill", name] in runner.verbs("kill")
    assert ["docker", "rm", "-f", name] in runner.verbs("rm")


def test_run_without_should_cancel_is_not_cancelled_and_kills_nothing(
    tmp_path: Path,
) -> None:
    runner = BlockingRunner()
    runner.killed.set()  # the run returns at once
    sandbox, workdir = _sandbox(tmp_path, runner)

    result = sandbox.run(["python", "/work/main.py"], workdir)

    assert not result.cancelled
    assert runner.verbs("kill") == []


def test_run_given_should_cancel_never_true_is_not_cancelled(tmp_path: Path) -> None:
    runner = BlockingRunner()
    sandbox, workdir = _sandbox(tmp_path, runner)
    threading.Timer(0.7, runner.killed.set).start()  # the code ends by itself

    result = sandbox.run(
        ["python", "/work/main.py"], workdir, should_cancel=lambda: False
    )

    assert not result.cancelled


def test_run_given_should_cancel_raises_keeps_running_until_the_end(
    tmp_path: Path,
) -> None:
    runner = BlockingRunner()
    sandbox, workdir = _sandbox(tmp_path, runner)
    threading.Timer(0.7, runner.killed.set).start()

    def broken() -> bool:
        raise OSError("database unreachable")

    result = sandbox.run(["python", "/work/main.py"], workdir, should_cancel=broken)

    assert not result.cancelled
