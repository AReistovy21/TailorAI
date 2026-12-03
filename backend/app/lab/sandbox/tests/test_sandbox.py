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


def _flag_value(args: list[str], flag: str) -> str:
    idx = args.index(flag)
    return args[idx + 1]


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
        "--pull",
        "never",
        "--network",
        "none",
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
        "tailorai-sandbox:latest",
        "python",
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
    )

    args = build_run_args(
        runtime="docker",
        image="tailorai-sandbox:latest",
        container_name="tailor-sbx-lim1",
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
        argv=["python", "-c", payload],
        workdir=workdir,
        data_dir=data_dir,
        limits=SandboxLimits(),
    )

    image_idx = args.index("tailorai-sandbox:latest")
    assert args[image_idx + 1 :] == ["python", "-c", payload]
    assert "sh" not in args
    assert "bash" not in args
    assert "-c" == args[image_idx + 2]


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
            argv=["python", "-V"],
            workdir=workdir,
            data_dir=data_dir,
            limits=SandboxLimits(),
        )

    assert exc_info.value.code == "sandbox_unavailable"


@pytest.mark.parametrize("bad_argv", [[], ["python", "ok\0bad"]])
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
    image_ok: bool = True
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
            ok = cmd[0] in self.info_ok
            return ProcessOutput(0 if ok else 1, "", "" if ok else "daemon down", False)
        if len(cmd) >= 3 and cmd[1] == "image" and cmd[2] == "inspect":
            return ProcessOutput(0 if self.image_ok else 1, "", "", False)
        if len(cmd) >= 2 and cmd[1] in {"kill", "rm"}:
            return ProcessOutput(0, "", "", False)
        return self.run_output


def test_container_sandbox_given_successful_run_returns_result_and_passes_flags(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    runner = _FakeRunner(
        run_output=ProcessOutput(0, "passed\n", "warn\n", False),
    )
    sandbox = ContainerSandbox(
        data_dir=data_dir,
        image="tailorai-sandbox:latest",
        which=lambda name: "/usr/bin/docker" if name == "docker" else None,
        runner=runner,
    )

    result = sandbox.run(["python", "-m", "pytest"], workdir, SandboxLimits())

    assert result == SandboxResult(
        exit_code=0, stdout="passed\n", stderr="warn\n", timed_out=False
    )
    run_cmds = [cmd for cmd, _, _ in runner.calls if len(cmd) > 1 and cmd[1] == "run"]
    assert len(run_cmds) == 1
    assert "--network" in run_cmds[0]
    assert "--pull" in run_cmds[0]
    assert _flag_value(run_cmds[0], "--name").startswith("tailor-sbx-")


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
    sandbox = ContainerSandbox(
        data_dir=data_dir,
        image="tailorai-sandbox:latest",
        which=lambda name: "/usr/bin/docker" if name == "docker" else None,
        runner=runner,
    )

    with pytest.raises(DomainError) as exc_info:
        sandbox.run(["python", "-V"], workdir, SandboxLimits())

    assert exc_info.value.code == "sandbox_image_missing"
    # Never pulls, never runs
    assert not any(
        len(cmd) > 1 and cmd[1] in {"pull", "run"} for cmd, _, _ in runner.calls
    )


def test_container_sandbox_given_timeout_kills_named_container(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "run-1"
    workdir.mkdir(parents=True)
    runner = _FakeRunner(
        run_output=ProcessOutput(-1, "partial", "", timed_out=True),
    )
    sandbox = ContainerSandbox(
        data_dir=data_dir,
        image="tailorai-sandbox:latest",
        which=lambda name: "/usr/bin/docker" if name == "docker" else None,
        runner=runner,
    )

    result = sandbox.run(["sleep", "999"], workdir, SandboxLimits(timeout_s=1.0))

    assert result.timed_out is True
    run_cmd = next(cmd for cmd, _, _ in runner.calls if cmd[1] == "run")
    container_name = _flag_value(run_cmd, "--name")
    kill_cmds = [cmd for cmd, _, _ in runner.calls if cmd[1] == "kill"]
    assert kill_cmds == [["docker", "kill", container_name]]


def test_run_bounded_subprocess_given_oversized_output_caps_bytes() -> None:
    code = "import sys; sys.stdout.write('A' * 4096); sys.stderr.write('B' * 4096)"
    out = run_bounded_subprocess(
        [sys.executable, "-c", code], timeout_s=10.0, max_output_bytes=128
    )

    assert out.exit_code == 0
    assert out.timed_out is False
    assert len(out.stdout.encode("utf-8")) == 128
    assert len(out.stderr.encode("utf-8")) == 128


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
    if expected_available:
        assert status.reason is None
    else:
        assert status.reason is not None and len(status.reason) > 0


class _FakeSandbox:
    """Minimal in-memory Sandbox implementation for protocol conformance tests."""

    def run(
        self,
        argv: Sequence[str],
        workdir: Path,
        limits: SandboxLimits | None = None,
    ) -> SandboxResult:
        _ = (argv, workdir, limits)
        return SandboxResult(exit_code=0, stdout="ok", stderr="", timed_out=False)

    def status(self) -> SandboxStatus:
        return SandboxStatus(
            available=True, runtime="docker", image_present=True, reason=None
        )


def test_sandbox_protocol_given_adapter_and_fake_both_behave_alike(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    workdir = data_dir / "work"
    workdir.mkdir(parents=True)
    real_adapter = ContainerSandbox(
        data_dir=data_dir,
        image="tailorai-sandbox:latest",
        which=lambda name: "/usr/bin/docker" if name == "docker" else None,
        runner=_FakeRunner(run_output=ProcessOutput(0, "ok", "", False)),
    )
    implementations: list[Sandbox] = [real_adapter, _FakeSandbox()]

    for impl in implementations:
        res = impl.run(["echo", "ok"], workdir, SandboxLimits())
        assert res == SandboxResult(
            exit_code=0, stdout="ok", stderr="", timed_out=False
        )
        st = impl.status()
        assert st.available is True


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


# ---------------------------------------------------------------------------
# 5. Real container smoke test (skipped when no runtime / local image exists)
# ---------------------------------------------------------------------------


def _find_local_shell_image(runtime: Literal["docker", "podman"]) -> str | None:
    """Pick an already-local lightweight image without ever pulling."""
    candidates = [
        "tailorai-sandbox:latest",
        "python:3.12-slim",
        "alpine:latest",
        "redis:7-alpine",
        "postgres:16-alpine",
    ]
    for image in candidates:
        probe = subprocess.run(
            [runtime, "image", "inspect", image],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
        if probe.returncode == 0:
            return image
    return None


def test_container_sandbox_given_real_runtime_enforces_isolation(
    tmp_path: Path,
) -> None:
    runtime: Literal["docker", "podman"] | None = None
    for candidate in ("docker", "podman"):
        if shutil.which(candidate) is None:
            continue
        probe = subprocess.run(
            [candidate, "info"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
        if probe.returncode == 0:
            runtime = candidate
            break
    if runtime is None:
        pytest.skip("no running Docker or Podman runtime available on this host")

    image = _find_local_shell_image(runtime)
    if image is None:
        pytest.skip(f"{runtime} is running but no suitable local image is present")

    data_dir = tmp_path / "data"
    workdir = data_dir / "smoke"
    workdir.mkdir(parents=True)
    (workdir / "hello.txt").write_text("sandbox-ok", encoding="utf-8")

    sandbox = ContainerSandbox(data_dir=data_dir, image=image)
    # Use /bin/cat (no shell) to verify bind-mount read works in the container.
    result = sandbox.run(
        ["/bin/cat", "/work/hello.txt"],
        workdir,
        SandboxLimits(timeout_s=15.0, writable=False),
    )

    assert result.timed_out is False
    assert result.exit_code == 0
    assert result.stdout == "sandbox-ok"

    # Verify read-only mount rejects writes.
    write_attempt = sandbox.run(
        ["/bin/touch", "/work/escape.txt"],
        workdir,
        SandboxLimits(timeout_s=15.0, writable=False),
    )
    assert write_attempt.exit_code != 0
    assert not (workdir / "escape.txt").exists()
