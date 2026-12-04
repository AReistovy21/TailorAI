"""P8.1 tests: D3 container sandbox (argument builder, adapter, endpoint, smoke)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.errors import DomainError
from app.lab.downloads.paths import UnsafePathError
from app.lab.machines.target import LOCAL_MACHINE_ID
from app.lab.sandbox.service import (
    CONTAINER_WORKDIR,
    NON_ROOT_USER,
    ContainerRuntime,
    ContainerSandbox,
    ProcessOutput,
    Sandbox,
    SandboxLimits,
    SandboxResult,
    SandboxStatus,
    build_run_args,
    run_bounded_subprocess,
)
from conftest import LoginFactory

RUN_ID = "0123456789abcdef"
IMAGE_ID = "sha256:" + "ab" * 32


def _flag_value(args: list[str], flag: str) -> str:
    idx = args.index(flag)
    return args[idx + 1]


def _flag_values(args: list[str], flag: str) -> list[str]:
    return [args[i + 1] for i, arg in enumerate(args) if arg == flag]


# ---------------------------------------------------------------------------
# 1. Pure function: build_run_args & SandboxLimits
# ---------------------------------------------------------------------------


def test_build_run_args_given_valid_inputs_includes_every_d3_isolation_flag(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "runs" / "job-1"
    workdir.mkdir(parents=True)
    limits = SandboxLimits()

    args = build_run_args(
        runtime="docker",
        image="tailorai-sandbox:latest",
        container_name="tailor-sbx-abc123",
        run_id=RUN_ID,
        argv=["python", "-m", "pytest", "-q"],
        workdir=workdir,
        data_dir=data_dir,
        limits=limits,
    )

    expected = [
        "docker",
        "run",
        "--rm",
        "--name",
        "tailor-sbx-abc123",
        "--label",
        "tailorai.sandbox=1",
        "--label",
        f"tailorai.sandbox.run={RUN_ID}",
        "--pull",
        "never",
        "--network",
        "none",
        "--log-driver",
        "none",
        "--ipc",
        "none",
        "--cgroupns",
        "private",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=64m",
        "--cpus",
        "1",
        "--memory",
        "512m",
        "--memory-swap",
        "512m",
        "--pids-limit",
        "64",
        "--ulimit",
        "nofile=256:256",
        "--ulimit",
        f"fsize={64 * 1024 * 1024}:{64 * 1024 * 1024}",
        "--ulimit",
        "core=0:0",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--user",
        NON_ROOT_USER,
        "--mount",
        f"type=bind,source={workdir.resolve()},target={CONTAINER_WORKDIR},readonly",
        "--workdir",
        CONTAINER_WORKDIR,
        "--entrypoint",
        "python",
        "tailorai-sandbox:latest",
        "-m",
        "pytest",
        "-q",
    ]
    assert args == expected


def test_build_run_args_given_podman_runtime_uses_podman_binary(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)

    args = build_run_args(
        runtime="podman",
        image="tailorai-sandbox:latest",
        container_name="tailor-sbx-pod1",
        run_id=RUN_ID,
        argv=["python", "script.py"],
        workdir=workdir,
        data_dir=data_dir,
        limits=SandboxLimits(),
    )

    assert args[0] == "podman"
    assert _flag_value(args, "--network") == "none"
    assert "--read-only" in args
    assert _flag_value(args, "--cap-drop") == "ALL"
    assert _flag_value(args, "--security-opt") == "no-new-privileges"


def test_build_run_args_given_custom_limits_applies_cpu_memory_pids_and_tmpfs(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)
    limits = SandboxLimits(
        timeout_s=12.0,
        cpus=2.5,
        memory_mb=1024,
        pids=128,
        tmpfs_mb=128,
        max_output_bytes=4096,
        open_files=512,
        file_size_mb=8,
    )

    args = build_run_args(
        runtime="docker",
        image="tailorai-sandbox:latest",
        container_name="tailor-sbx-lim1",
        run_id=RUN_ID,
        argv=["echo", "hi"],
        workdir=workdir,
        data_dir=data_dir,
        limits=limits,
    )

    assert _flag_value(args, "--cpus") == "2.5"
    assert _flag_value(args, "--memory") == "1024m"
    assert _flag_value(args, "--memory-swap") == "1024m"
    assert _flag_value(args, "--pids-limit") == "128"
    assert _flag_value(args, "--tmpfs") == "/tmp:rw,noexec,nosuid,nodev,size=128m"
    assert _flag_values(args, "--ulimit") == [
        "nofile=512:512",
        "fsize=8388608:8388608",
        "core=0:0",
    ]


def test_build_run_args_given_any_limits_never_weakens_the_security_profile(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)

    for runtime in ("docker", "podman"):
        args = build_run_args(
            runtime=runtime,
            image=IMAGE_ID,
            container_name="tailor-sbx-sec1",
            run_id=RUN_ID,
            argv=["python", "-V"],
            workdir=workdir,
            data_dir=data_dir,
            limits=SandboxLimits(writable=True),
        )

        assert _flag_value(args, "--cap-drop") == "ALL"
        assert "--cap-add" not in args
        assert _flag_values(args, "--security-opt") == ["no-new-privileges"]
        assert not any("unconfined" in arg or "seccomp" in arg for arg in args)
        assert "--privileged" not in args
        assert _flag_value(args, "--ipc") == "none"
        assert _flag_value(args, "--cgroupns") == "private"
        assert _flag_value(args, "--network") == "none"
        assert _flag_value(args, "--log-driver") == "none"
        assert not any(u.startswith("nproc=") for u in _flag_values(args, "--ulimit"))
        assert args[-2:] == [IMAGE_ID, "-V"]


@pytest.mark.parametrize("bad_run_id", ["", "XYZ", "0123456789abcdef\n", "a=b,c"])
def test_build_run_args_given_invalid_run_id_raises_value_error(
    tmp_path: Path, bad_run_id: str
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)

    with pytest.raises(ValueError):
        build_run_args(
            runtime="docker",
            image=IMAGE_ID,
            container_name="tailor-sbx-rid",
            run_id=bad_run_id,
            argv=["python", "-V"],
            workdir=workdir,
            data_dir=data_dir,
            limits=SandboxLimits(),
        )


def test_build_run_args_given_data_dir_with_comma_raises_unsafe_path(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data,readonly=false"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)

    with pytest.raises(UnsafePathError):
        build_run_args(
            runtime="docker",
            image=IMAGE_ID,
            container_name="tailor-sbx-cma",
            run_id=RUN_ID,
            argv=["python", "-V"],
            workdir=workdir,
            data_dir=data_dir,
            limits=SandboxLimits(),
        )


def test_build_run_args_given_writable_true_omits_readonly_mount_option(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)

    args = build_run_args(
        runtime="docker",
        image="tailorai-sandbox:latest",
        container_name="tailor-sbx-rw1",
        run_id=RUN_ID,
        argv=["python", "run.py"],
        workdir=workdir,
        data_dir=data_dir,
        limits=SandboxLimits(writable=True),
    )

    mount = _flag_value(args, "--mount")
    assert mount == f"type=bind,source={workdir.resolve()},target={CONTAINER_WORKDIR}"
    assert "readonly" not in mount


def test_build_run_args_given_shell_metacharacters_in_argv_passes_them_verbatim(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)
    payload = "print(1); rm -rf / && $(id) `uname`"

    args = build_run_args(
        runtime="docker",
        image="tailorai-sandbox:latest",
        container_name="tailor-sbx-sh1",
        run_id=RUN_ID,
        argv=["python", "-c", payload],
        workdir=workdir,
        data_dir=data_dir,
        limits=SandboxLimits(),
    )

    image_idx = args.index("tailorai-sandbox:latest")
    assert args[image_idx - 2 : image_idx] == ["--entrypoint", "python"]
    assert args[image_idx + 1 :] == ["-c", payload]
    assert "sh" not in args
    assert "bash" not in args


def test_build_run_args_given_missing_runtime_raises_sandbox_unavailable(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)

    with pytest.raises(DomainError) as exc_info:
        build_run_args(
            runtime=None,
            image="tailorai-sandbox:latest",
            container_name="tailor-sbx-none",
            run_id=RUN_ID,
            argv=["python", "-V"],
            workdir=workdir,
            data_dir=data_dir,
            limits=SandboxLimits(),
        )

    assert exc_info.value.code == "sandbox_unavailable"


@pytest.mark.parametrize(
    "bad_argv",
    [
        [],
        ["python", "ok\0bad"],
        ["", "-V"],
        ["--privileged", "-V"],
        ['["sh", "-c"]', "id"],
    ],
)
def test_build_run_args_given_invalid_argv_raises_value_error(
    tmp_path: Path, bad_argv: list[str]
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)

    with pytest.raises(ValueError):
        build_run_args(
            runtime="docker",
            image="tailorai-sandbox:latest",
            container_name="tailor-sbx-bad",
            run_id=RUN_ID,
            argv=bad_argv,
            workdir=workdir,
            data_dir=data_dir,
            limits=SandboxLimits(),
        )


@pytest.mark.parametrize(
    ("image", "container_name"),
    [
        ("", "tailor-sbx-1"),
        ("--privileged", "tailor-sbx-1"),
        ("img with space", "tailor-sbx-1"),
        ("tailorai-sandbox:latest", ""),
        ("tailorai-sandbox:latest", "--rm"),
        ("tailorai-sandbox:latest", "bad name"),
    ],
)
def test_build_run_args_given_invalid_image_or_name_raises_value_error(
    tmp_path: Path, image: str, container_name: str
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)

    with pytest.raises(ValueError):
        build_run_args(
            runtime="docker",
            image=image,
            container_name=container_name,
            run_id=RUN_ID,
            argv=["python", "-V"],
            workdir=workdir,
            data_dir=data_dir,
            limits=SandboxLimits(),
        )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"timeout_s": 0},
        {"timeout_s": -1.0},
        {"timeout_s": float("inf")},
        {"cpus": 0},
        {"cpus": -0.5},
        {"memory_mb": 0},
        {"pids": 0},
        {"max_output_bytes": 0},
        {"tmpfs_mb": 0},
        {"open_files": 0},
        {"file_size_mb": 0},
    ],
)
def test_sandbox_limits_given_non_positive_values_raises_value_error(
    kwargs: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        SandboxLimits(**kwargs)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 2. Security-sensitive path confinement tests
# ---------------------------------------------------------------------------


def test_build_run_args_given_workdir_outside_data_dir_raises_unsafe_path(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()

    for bad_workdir in (
        outside,
        data_dir / ".." / "outside",
        data_dir,  # mounting the entire data_dir itself is forbidden
    ):
        with pytest.raises(UnsafePathError):
            build_run_args(
                runtime="docker",
                image="tailorai-sandbox:latest",
                container_name="tailor-sbx-esc",
                run_id=RUN_ID,
                argv=["ls"],
                workdir=bad_workdir,
                data_dir=data_dir,
                limits=SandboxLimits(),
            )


def test_build_run_args_given_symlink_escaping_data_dir_raises_unsafe_path(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    outside = tmp_path / "outside"
    data_dir.mkdir()
    outside.mkdir()
    link = data_dir / "escape"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("this account cannot create symbolic links")

    with pytest.raises(UnsafePathError):
        build_run_args(
            runtime="docker",
            image="tailorai-sandbox:latest",
            container_name="tailor-sbx-sym",
            run_id=RUN_ID,
            argv=["ls"],
            workdir=link,
            data_dir=data_dir,
            limits=SandboxLimits(),
        )


@pytest.mark.parametrize("bad_name", ["work,readonly=false", "CON", "NUL", "a\0b"])
def test_build_run_args_given_hostile_workdir_component_raises_unsafe_path(
    tmp_path: Path, bad_name: str
) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    with pytest.raises(UnsafePathError):
        build_run_args(
            runtime="docker",
            image="tailorai-sandbox:latest",
            container_name="tailor-sbx-inj",
            run_id=RUN_ID,
            argv=["ls"],
            workdir=data_dir / bad_name,
            data_dir=data_dir,
            limits=SandboxLimits(),
        )


# ---------------------------------------------------------------------------
# 3. Adapter tests (ContainerSandbox with faked subprocess)
# ---------------------------------------------------------------------------


@dataclass
class _FakeRunner:
    """Records every subprocess invocation and returns scripted results."""

    calls: list[tuple[list[str], float, int]] = field(default_factory=list)
    info_ok: set[str] = field(default_factory=lambda: {"docker"})
    info_stdout: dict[str, str] = field(
        default_factory=lambda: {
            "docker": '["name=seccomp,profile=builtin","name=cgroupns"]\n',
            "podman": "false\n",
        }
    )
    image_ok: bool = True
    ps_stdout: str = ""
    run_output: ProcessOutput = field(
        default_factory=lambda: ProcessOutput(
            exit_code=0, stdout="hello\n", stderr="", timed_out=False
        )
    )

    def __call__(
        self, argv: Sequence[str], timeout_s: float, max_output_bytes: int
    ) -> ProcessOutput:
        cmd = list(argv)
        self.calls.append((cmd, timeout_s, max_output_bytes))
        if len(cmd) >= 2 and cmd[1] == "info":
            if cmd[0] not in self.info_ok:
                return ProcessOutput(1, "", "daemon down", False)
            return ProcessOutput(0, self.info_stdout[cmd[0]], "", False)
        if len(cmd) >= 3 and cmd[1] == "image" and cmd[2] == "inspect":
            if not self.image_ok:
                return ProcessOutput(1, "", "No such image", False)
            return ProcessOutput(0, IMAGE_ID + "\n", "", False)
        if len(cmd) >= 2 and cmd[1] == "ps":
            return ProcessOutput(0, self.ps_stdout, "", False)
        if len(cmd) >= 2 and cmd[1] in {"kill", "rm"}:
            return ProcessOutput(0, "", "", False)
        return self.run_output

    def commands(self, verb: str) -> list[list[str]]:
        return [cmd for cmd, _, _ in self.calls if len(cmd) > 1 and cmd[1] == verb]


@dataclass
class _FakeClock:
    """Injectable wall clock so cache and sweep tests never sleep."""

    now: float = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def _docker_sandbox(
    data_dir: Path, runner: _FakeRunner, clock: _FakeClock | None = None
) -> ContainerSandbox:
    return ContainerSandbox(
        data_dir=data_dir,
        image="tailorai-sandbox:latest",
        which=lambda name: "/usr/bin/docker" if name == "docker" else None,
        runner=runner,
        clock=clock if clock is not None else _FakeClock(),
    )


def test_container_sandbox_given_successful_run_returns_result_and_passes_flags(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    runner = _FakeRunner(
        run_output=ProcessOutput(0, "passed\n", "warn\n", False),
    )
    sandbox = _docker_sandbox(data_dir, runner)

    result = sandbox.run(["python", "-m", "pytest"], workdir, SandboxLimits())

    assert result == SandboxResult(
        exit_code=0,
        stdout="passed\n",
        stderr="warn\n",
        timed_out=False,
        truncated=False,
    )
    run_cmds = runner.commands("run")
    assert len(run_cmds) == 1
    assert "--network" in run_cmds[0]
    assert "--pull" in run_cmds[0]
    assert _flag_value(run_cmds[0], "--name").startswith("tailor-sbx-")


def test_container_sandbox_given_tag_runs_the_resolved_image_id(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    runner = _FakeRunner()
    sandbox = _docker_sandbox(data_dir, runner)

    sandbox.run(["python", "-m", "pytest"], workdir, SandboxLimits())

    inspects = runner.commands("image")
    assert inspects == [
        ["docker", "image", "inspect", "--format", "{{.Id}}", "tailorai-sandbox:latest"]
    ]
    run_cmd = runner.commands("run")[0]
    assert "tailorai-sandbox:latest" not in run_cmd
    assert run_cmd[-3:] == [IMAGE_ID, "-m", "pytest"]
    assert _flag_value(run_cmd, "--entrypoint") == "python"


def test_container_sandbox_given_malformed_image_id_raises_sandbox_image_missing(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)

    class _BadIdRunner(_FakeRunner):
        def __call__(
            self, argv: Sequence[str], timeout_s: float, max_output_bytes: int
        ) -> ProcessOutput:
            if list(argv)[1:3] == ["image", "inspect"]:
                self.calls.append((list(argv), timeout_s, max_output_bytes))
                return ProcessOutput(0, "--privileged\n", "", False)
            return super().__call__(argv, timeout_s, max_output_bytes)

    runner = _BadIdRunner()
    sandbox = _docker_sandbox(data_dir, runner)

    with pytest.raises(DomainError) as exc_info:
        sandbox.run(["python", "-V"], workdir, SandboxLimits())

    assert exc_info.value.code == "sandbox_image_missing"
    assert runner.commands("run") == []


def test_container_sandbox_given_run_labels_container_with_run_id(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    clock = _FakeClock(now=2_000_000.0)
    runner = _FakeRunner()
    sandbox = _docker_sandbox(data_dir, runner, clock)

    sandbox.run(["python", "-V"], workdir, SandboxLimits(timeout_s=10.0))

    run_cmd = runner.commands("run")[0]
    labels = _flag_values(run_cmd, "--label")
    assert labels[0] == "tailorai.sandbox=1"
    run_label = labels[1]
    assert run_label.startswith("tailorai.sandbox.run=")
    run_id = run_label.removeprefix("tailorai.sandbox.run=")
    # name carries the deadline (start + timeout) so a sweep can tell dead runs
    assert _flag_value(run_cmd, "--name") == f"tailor-sbx-2000010-{run_id}"


def test_container_sandbox_given_leftover_containers_sweeps_only_dead_runs(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    clock = _FakeClock(now=2_000_000.0)
    dead = "tailor-sbx-1999000-aaaaaaaaaaaaaaaa"  # deadline long past
    in_grace = "tailor-sbx-1999990-bbbbbbbbbbbbbbbb"  # past, but inside the grace
    alive = "tailor-sbx-2000500-cccccccccccccccc"  # another live run
    foreign = "someone-else"  # labelled but not ours: never touched
    runner = _FakeRunner(ps_stdout=f"{dead}\n{in_grace}\n{alive}\n{foreign}\n")
    sandbox = _docker_sandbox(data_dir, runner, clock)

    sandbox.run(["python", "-V"], workdir, SandboxLimits())

    assert runner.commands("ps") == [
        [
            "docker",
            "ps",
            "-a",
            "--filter",
            "label=tailorai.sandbox=1",
            "--format",
            "{{.Names}}",
        ]
    ]
    assert runner.commands("rm") == [["docker", "rm", "-f", dead]]
    verbs = [cmd[1] for cmd, _, _ in runner.calls]
    assert verbs.index("rm") < verbs.index("run")


def test_container_sandbox_given_missing_runtime_raises_sandbox_unavailable(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    runner = _FakeRunner(info_ok=set())
    sandbox = ContainerSandbox(
        data_dir=data_dir,
        image="tailorai-sandbox:latest",
        which=lambda _name: None,
        runner=runner,
    )

    with pytest.raises(DomainError) as exc_info:
        sandbox.run(["python", "-V"], workdir, SandboxLimits())

    assert exc_info.value.code == "sandbox_unavailable"
    assert runner.calls == []  # no fallback subprocess executed


def test_container_sandbox_given_missing_image_raises_sandbox_image_missing(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    runner = _FakeRunner(image_ok=False)
    sandbox = _docker_sandbox(data_dir, runner)

    with pytest.raises(DomainError) as exc_info:
        sandbox.run(["python", "-V"], workdir, SandboxLimits())

    assert exc_info.value.code == "sandbox_image_missing"
    # Never pulls, never runs
    assert runner.commands("pull") == [] and runner.commands("run") == []


def test_container_sandbox_given_timeout_kills_named_container(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    runner = _FakeRunner(
        run_output=ProcessOutput(-1, "partial", "", timed_out=True),
    )
    sandbox = _docker_sandbox(data_dir, runner)

    result = sandbox.run(["sleep", "999"], workdir, SandboxLimits(timeout_s=1.0))

    assert result.timed_out is True
    container_name = _flag_value(runner.commands("run")[0], "--name")
    assert runner.commands("kill") == [["docker", "kill", container_name]]


def test_container_sandbox_given_truncated_output_reports_truncated(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    runner = _FakeRunner(
        run_output=ProcessOutput(0, "AAAA", "", False, truncated=True),
    )
    sandbox = _docker_sandbox(data_dir, runner)

    result = sandbox.run(["python", "-V"], workdir, SandboxLimits())

    assert result.truncated is True


def test_run_bounded_subprocess_given_oversized_output_caps_bytes() -> None:
    code = "import sys; sys.stdout.write('A' * 4096); sys.stderr.write('B' * 4096)"
    out = run_bounded_subprocess(
        [sys.executable, "-c", code], timeout_s=10.0, max_output_bytes=128
    )

    assert out.exit_code == 0
    assert out.timed_out is False
    assert len(out.stdout.encode("utf-8")) == 128
    assert len(out.stderr.encode("utf-8")) == 128
    assert out.truncated is True


@pytest.mark.parametrize(
    ("stdout_len", "stderr_len", "expected"),
    [(128, 0, False), (0, 128, False), (129, 0, True), (0, 129, True)],
)
def test_run_bounded_subprocess_given_output_at_cap_boundary_reports_truncated(
    stdout_len: int, stderr_len: int, expected: bool
) -> None:
    code = (
        f"import sys; sys.stdout.write('A' * {stdout_len}); "
        f"sys.stderr.write('B' * {stderr_len})"
    )
    out = run_bounded_subprocess(
        [sys.executable, "-c", code], timeout_s=10.0, max_output_bytes=128
    )

    assert out.truncated is expected
    assert len(out.stdout) == min(stdout_len, 128)
    assert len(out.stderr) == min(stderr_len, 128)


@pytest.mark.parametrize(
    ("binaries", "info_ok", "image_ok", "expected_available", "expected_runtime"),
    [
        ({"docker"}, {"docker"}, True, True, "docker"),
        ({"podman"}, {"podman"}, True, True, "podman"),
        ({"docker"}, {"docker"}, False, False, "docker"),
        ({"docker"}, set(), True, False, None),
        (set(), set(), False, False, None),
    ],
)
def test_container_sandbox_status_given_environment_reports_expected_state(
    tmp_path: Path,
    binaries: set[str],
    info_ok: set[str],
    image_ok: bool,
    expected_available: bool,
    expected_runtime: ContainerRuntime | None,
) -> None:
    runner = _FakeRunner(info_ok=info_ok, image_ok=image_ok)
    sandbox = ContainerSandbox(
        data_dir=tmp_path,
        image="tailorai-sandbox:latest",
        which=lambda name: f"/usr/bin/{name}" if name in binaries else None,
        runner=runner,
    )

    status = sandbox.status()

    assert status.available is expected_available
    assert status.runtime == expected_runtime
    assert status.image_present is (expected_runtime is not None and image_ok)
    assert status.rootless is False
    if expected_available:
        assert status.reason is None
    else:
        assert status.reason is not None and len(status.reason) > 0


@pytest.mark.parametrize(
    ("runtime", "info_stdout", "expected_rootless"),
    [
        ("docker", '["name=seccomp,profile=builtin","name=rootless"]\n', True),
        ("docker", '["name=seccomp,profile=builtin","name=cgroupns"]\n', False),
        ("docker", "not json\n", False),
        ("docker", '{"name": "rootless"}\n', False),
        ("podman", "true\n", True),
        ("podman", "false\n", False),
        ("podman", "garbage\n", False),
    ],
)
def test_container_sandbox_status_given_info_output_reports_rootless(
    tmp_path: Path,
    runtime: ContainerRuntime,
    info_stdout: str,
    expected_rootless: bool,
) -> None:
    runner = _FakeRunner(info_ok={runtime}, info_stdout={runtime: info_stdout})
    sandbox = ContainerSandbox(
        data_dir=tmp_path,
        image="tailorai-sandbox:latest",
        which=lambda name: f"/usr/bin/{name}" if name == runtime else None,
        runner=runner,
    )

    status = sandbox.status()

    assert status.rootless is expected_rootless
    # not rootless is a warning only: the sandbox stays available (owner, option A)
    assert status.available is True
    info_cmd = runner.commands("info")[0]
    expected_format = (
        "{{json .SecurityOptions}}"
        if runtime == "docker"
        else "{{.Host.Security.Rootless}}"
    )
    assert info_cmd == [runtime, "info", "--format", expected_format]


def test_container_sandbox_given_rootful_runtime_still_runs(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    runner = _FakeRunner()  # default docker info has no name=rootless
    sandbox = _docker_sandbox(data_dir, runner)

    result = sandbox.run(["python", "-V"], workdir, SandboxLimits())

    assert result.exit_code == 0
    assert len(runner.commands("run")) == 1


def test_container_sandbox_status_given_calls_within_30s_uses_cache(
    tmp_path: Path,
) -> None:
    clock = _FakeClock()
    runner = _FakeRunner()
    sandbox = _docker_sandbox(tmp_path, runner, clock)

    first = sandbox.status()
    clock.now += 29.0
    second = sandbox.status()

    assert second == first
    assert len(runner.commands("info")) == 1
    assert len(runner.commands("image")) == 1


def test_container_sandbox_status_given_cache_expired_probes_again(
    tmp_path: Path,
) -> None:
    clock = _FakeClock()
    runner = _FakeRunner()
    sandbox = _docker_sandbox(tmp_path, runner, clock)

    sandbox.status()
    runner.image_ok = False
    clock.now += 31.0
    later = sandbox.status()

    assert len(runner.commands("info")) == 2
    assert later.image_present is False
    assert later.available is False


def test_container_sandbox_status_given_dead_containers_sweeps_them(
    tmp_path: Path,
) -> None:
    clock = _FakeClock(now=2_000_000.0)
    dead = "tailor-sbx-1999000-aaaaaaaaaaaaaaaa"
    alive = "tailor-sbx-2000500-cccccccccccccccc"
    runner = _FakeRunner(ps_stdout=f"{dead}\n{alive}\n")
    sandbox = _docker_sandbox(tmp_path, runner, clock)

    status = sandbox.status()

    assert status.available is True
    assert runner.commands("rm") == [["docker", "rm", "-f", dead]]


def test_container_sandbox_status_given_image_missing_still_sweeps(
    tmp_path: Path,
) -> None:
    clock = _FakeClock(now=2_000_000.0)
    dead = "tailor-sbx-1999000-aaaaaaaaaaaaaaaa"
    runner = _FakeRunner(image_ok=False, ps_stdout=f"{dead}\n")
    sandbox = _docker_sandbox(tmp_path, runner, clock)

    sandbox.status()

    assert runner.commands("rm") == [["docker", "rm", "-f", dead]]


def test_container_sandbox_status_given_no_runtime_runs_no_sweep(
    tmp_path: Path,
) -> None:
    runner = _FakeRunner(info_ok=set())
    sandbox = ContainerSandbox(
        data_dir=tmp_path,
        image="tailorai-sandbox:latest",
        which=lambda _name: None,
        runner=runner,
    )

    sandbox.status()

    assert runner.calls == []


def test_container_sandbox_status_given_cached_status_runs_no_second_sweep(
    tmp_path: Path,
) -> None:
    clock = _FakeClock()
    runner = _FakeRunner()
    sandbox = _docker_sandbox(tmp_path, runner, clock)

    sandbox.status()
    clock.now += 10.0
    sandbox.status()

    assert len(runner.commands("ps")) == 1


class _FakeSandbox:
    """Minimal in-memory Sandbox implementation for protocol conformance tests."""

    def run(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits | None = None,
    ) -> SandboxResult:
        _ = (argv, workdir, limits)
        return SandboxResult(
            exit_code=0, stdout="ok", stderr="", timed_out=False, truncated=False
        )

    def status(self) -> SandboxStatus:
        return SandboxStatus(
            available=True,
            runtime="docker",
            image_present=True,
            rootless=False,
            reason=None,
        )


def test_sandbox_protocol_given_adapter_and_fake_both_behave_alike(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)
    real_adapter = _docker_sandbox(
        data_dir, _FakeRunner(run_output=ProcessOutput(0, "ok", "", False))
    )
    implementations: list[Sandbox] = [real_adapter, _FakeSandbox()]

    for impl in implementations:
        res = impl.run(["echo", "ok"], workdir, SandboxLimits())
        assert res == SandboxResult(
            exit_code=0, stdout="ok", stderr="", timed_out=False, truncated=False
        )
        st = impl.status()
        assert st.available is True
        assert st.rootless is False


# ---------------------------------------------------------------------------
# 4. Endpoint tests: GET /api/lab/sandbox
# ---------------------------------------------------------------------------


def test_get_sandbox_given_no_session_returns_401(client: FlaskClient) -> None:
    response = client.get("/api/lab/sandbox")

    assert response.status_code == 401


def test_get_sandbox_given_authenticated_returns_200_with_status_shape(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    login()
    app.extensions["lab_sandbox"] = _FakeSandbox()

    response = client.get("/api/lab/sandbox")

    assert response.status_code == 200
    assert response.get_json() == {
        "available": True,
        "runtime": "docker",
        "imagePresent": True,
        "rootless": False,
        "reason": None,
    }


def test_get_sandbox_given_unavailable_sandbox_returns_200_with_reason(
    app: Flask, client: FlaskClient, login: LoginFactory, tmp_path: Path
) -> None:
    login()
    app.extensions["lab_sandbox"] = ContainerSandbox(
        data_dir=tmp_path,
        image="tailorai-sandbox:latest",
        which=lambda _name: None,
        runner=_FakeRunner(info_ok=set()),
    )

    response = client.get("/api/lab/sandbox")

    assert response.status_code == 200
    body = response.get_json()
    assert body["available"] is False
    assert body["runtime"] is None
    assert body["imagePresent"] is False
    assert body["rootless"] is False
    assert isinstance(body["reason"], str) and len(body["reason"]) > 0


def test_get_sandbox_given_local_machine_id_returns_200(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    login()
    app.extensions["lab_sandbox"] = _FakeSandbox()

    response = client.get(f"/api/lab/sandbox?machineId={LOCAL_MACHINE_ID}")

    assert response.status_code == 200


def test_get_sandbox_given_unknown_machine_id_returns_404(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()

    response = client.get(f"/api/lab/sandbox?machineId={uuid.uuid4()}")

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "machine_not_found"


def test_get_sandbox_given_invalid_machine_id_returns_422(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()

    response = client.get("/api/lab/sandbox?machineId=not-a-uuid")

    assert response.status_code == 422


def test_get_sandbox_given_rootless_runtime_returns_rootless_true(
    app: Flask, client: FlaskClient, login: LoginFactory, tmp_path: Path
) -> None:
    login()
    app.extensions["lab_sandbox"] = ContainerSandbox(
        data_dir=tmp_path,
        image="tailorai-sandbox:latest",
        which=lambda name: "/usr/bin/podman" if name == "podman" else None,
        runner=_FakeRunner(info_ok={"podman"}, info_stdout={"podman": "true\n"}),
    )

    response = client.get("/api/lab/sandbox")

    assert response.status_code == 200
    assert response.get_json() == {
        "available": True,
        "runtime": "podman",
        "imagePresent": True,
        "rootless": True,
        "reason": None,
    }


# ---------------------------------------------------------------------------
# 5. Real container test (skipped when no runtime or no local sandbox image)
# ---------------------------------------------------------------------------

SANDBOX_IMAGE = "tailorai-sandbox:latest"


def _real_runtime() -> Literal["docker", "podman"]:
    for candidate in ("docker", "podman"):
        if shutil.which(candidate) is None:
            continue
        probe = subprocess.run(
            [candidate, "image", "inspect", SANDBOX_IMAGE],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
        if probe.returncode == 0:
            return candidate
    pytest.skip(
        f"no running Docker/Podman with the local image {SANDBOX_IMAGE} "
        "(build it from backend/sandbox/Dockerfile)"
    )


def _root_user_image(runtime: str) -> str:
    """Tag a local copy of the sandbox image whose USER is root (no network)."""
    tag = "tailorai-sandbox-root-test:latest"
    subprocess.run(
        [runtime, "build", "-q", "-t", tag, "-"],
        input=f"FROM {SANDBOX_IMAGE}\nUSER 0:0\n",
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )
    return tag


def _leftover_sandbox_containers(runtime: str) -> list[str]:
    out = subprocess.run(
        [runtime, "ps", "-a", "--filter", "label=tailorai.sandbox=1", "-q"],
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    return out.stdout.split()


def test_container_sandbox_given_real_runtime_enforces_isolation(
    tmp_path: Path,
) -> None:
    runtime = _real_runtime()
    data_dir = tmp_path / "data"
    workdir = data_dir / "smoke"
    workdir.mkdir(parents=True)
    (workdir / "hello.txt").write_text("sandbox-ok", encoding="utf-8")
    sandbox = ContainerSandbox(data_dir=data_dir, image=SANDBOX_IMAGE)
    limits = SandboxLimits(timeout_s=30.0, memory_mb=64, pids=16)

    def py(code: str, run_limits: SandboxLimits = limits) -> SandboxResult:
        return sandbox.run(["python", "-c", code], workdir, run_limits)

    read = py("print(open('/work/hello.txt').read(), end='')")
    assert (read.exit_code, read.stdout) == (0, "sandbox-ok")

    user = py("import os; print(os.getuid(), os.getgid())")
    assert user.stdout.split() == ["65534", "65534"]

    proc_status = py("print(open('/proc/self/status').read())").stdout
    assert "CapEff:\t0000000000000000" in proc_status
    assert "NoNewPrivs:\t1" in proc_status
    assert "Seccomp:\t2" in proc_status

    rlimits = py(
        "import resource as r\n"
        "for name in ('RLIMIT_NOFILE', 'RLIMIT_FSIZE', 'RLIMIT_CORE'):\n"
        "    print(*r.getrlimit(getattr(r, name)))\n"
    )
    fsize = 64 * 1024 * 1024
    assert rlimits.stdout.splitlines() == ["256 256", f"{fsize} {fsize}", "0 0"]

    noexec = py(
        "import os, subprocess\n"
        "open('/tmp/x', 'w').write('#!/bin/sh\\necho ran\\n')\n"
        "os.chmod('/tmp/x', 0o755)\n"
        "try:\n"
        "    subprocess.run(['/tmp/x'], check=True)\n"
        "except PermissionError:\n"
        "    raise SystemExit(9)\n"
    )
    assert noexec.exit_code == 9, noexec.stderr
    assert "ran" not in noexec.stdout

    root_image = _root_user_image(runtime)
    try:
        as_root_image = ContainerSandbox(data_dir=data_dir, image=root_image).run(
            ["python", "-c", "import os; print(os.getuid())"], workdir, limits
        )
    finally:
        subprocess.run(
            [runtime, "image", "rm", "-f", root_image],
            capture_output=True,
            timeout=30,
            check=False,
        )
    assert as_root_image.stdout.strip() == "65534"

    logged = py("print('x' * 10)")
    assert logged.stdout == "x" * 10 + "\n"  # still arrives with --log-driver none

    net = py(
        "import socket\n"
        "try:\n"
        "    socket.create_connection(('1.1.1.1', 53), timeout=3)\n"
        "except OSError:\n"
        "    raise SystemExit(7)\n"
    )
    assert net.exit_code == 7, net.stderr

    for target in ("/work/escape.txt", "/etc/escape.txt", "/escape.txt"):
        write = py(f"open({target!r}, 'w').write('x')")
        assert write.exit_code != 0, target
    assert not (workdir / "escape.txt").exists()
    root_mount = py(
        "print(next(line.split()[3] for line in open('/proc/mounts')"
        " if line.split()[1] == '/'))"
    )
    assert "ro" in root_mount.stdout.strip().split(",")

    memory = py("b = bytearray(256 * 1024 * 1024); print('allocated')")
    assert memory.exit_code != 0 and "allocated" not in memory.stdout

    pids = py(
        "import threading, time\n"
        "ts = [threading.Thread(target=time.sleep, args=(5,)) for _ in range(64)]\n"
        "[t.start() for t in ts]\n"
        "print('started all')\n"
    )
    assert pids.exit_code != 0 and "started all" not in pids.stdout

    slow = py("import time; time.sleep(120)", SandboxLimits(timeout_s=5.0))
    assert slow.timed_out is True

    assert _leftover_sandbox_containers(runtime) == []
