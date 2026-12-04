"""P7.2 smoke: lint and execute in the real D3 container (Docker + tailorai-sandbox)."""

import json
import subprocess
import time
from pathlib import Path

import pytest

from app.lab.sandbox.service import SANDBOX_LABEL, ContainerSandbox
from app.lab.verification.gates import GateResult
from app.lab.verification.service import gate_line, run_gates

IMAGE = "tailorai-sandbox:latest"


@pytest.fixture
def sandbox(tmp_path: Path) -> ContainerSandbox:
    real = ContainerSandbox(data_dir=tmp_path, image=IMAGE)
    status = real.status()
    if not status.available:
        pytest.skip(f"real sandbox not available: {status.reason}")
    return real


def _gate(
    sandbox: ContainerSandbox, data_dir: Path, gate: str, code: str, timeout: int = 10
) -> GateResult:
    (result,) = run_gates(sandbox, data_dir, "python", code, [gate], timeout)  # type: ignore[list-item]
    return result


def _sandbox_containers() -> set[str]:
    out = subprocess.run(
        [
            "docker",
            "ps",
            "-a",
            "--filter",
            f"label={SANDBOX_LABEL}",
            "--format",
            "{{.Names}}",
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    return set(out.stdout.split())


def test_execute_given_print_passes(sandbox: ContainerSandbox, tmp_path: Path) -> None:
    result = _gate(sandbox, tmp_path, "execute", "print(1)\n")

    assert result.passed, result.message
    assert "1" in result.message


def test_execute_given_a_non_zero_exit_fails(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    result = _gate(sandbox, tmp_path, "execute", "raise SystemExit(3)\n")

    assert not result.passed
    assert "3" in result.message


def test_execute_given_an_endless_loop_times_out_and_leaves_no_container(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    before = _sandbox_containers()

    result = _gate(sandbox, tmp_path, "execute", "while True:\n    pass\n", timeout=2)

    assert not result.passed
    assert "timed out" in result.message
    assert _sandbox_containers() - before == set()


def test_execute_given_a_network_call_fails(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    code = "import socket\nsocket.create_connection(('1.1.1.1', 80), 2)\n"

    result = _gate(sandbox, tmp_path, "execute", code)

    assert not result.passed


def test_execute_given_a_write_outside_work_fails(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    code = "open('/opt/escape.txt', 'w').write('x')\n"

    result = _gate(sandbox, tmp_path, "execute", code)

    assert not result.passed
    assert "Read-only file system" in result.message or "denied" in result.message


def test_lint_given_an_unused_import_fails(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    result = _gate(sandbox, tmp_path, "lint", "import os\n")

    assert not result.passed
    assert "F401" in result.message


def test_lint_given_clean_code_passes(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    result = _gate(sandbox, tmp_path, "lint", "print(1)\n")

    assert result.passed, result.message


def test_execute_given_a_cancel_after_2_s_kills_the_container_and_returns_fast(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    before = _sandbox_containers()
    started = time.monotonic()

    (result,) = run_gates(
        sandbox,
        tmp_path,
        "python",
        "while True:\n    pass\n",
        ["execute"],
        900,
        lambda: time.monotonic() - started > 2,
    )

    assert time.monotonic() - started < 15
    assert not result.passed
    assert "cancelled" in result.message
    assert _sandbox_containers() - before == set()


def test_image_has_coreutils_timeout_for_the_backstop(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    workdir = tmp_path / "probe"
    workdir.mkdir()

    result = sandbox.run(["timeout", "--version"], workdir)

    assert result.exit_code == 0, result.stderr
    assert "coreutils" in result.stdout


def test_lint_given_a_file_level_noqa_still_fails(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    result = _gate(sandbox, tmp_path, "lint", "# ruff: noqa\nimport os\n")

    assert not result.passed
    assert "F401" in result.message


@pytest.mark.parametrize(
    "code",
    [
        "import sys\nsys.stdout.write(chr(1) * 4000)\nraise SystemExit(1)\n",
        "import sys\nsys.stdout.buffer.write(b'\xff' * 4000)\nraise SystemExit(1)\n",
    ],
    ids=["ctrl", "invalid_utf8"],
)
def test_execute_given_hostile_output_gives_a_valid_json_gate_line(
    sandbox: ContainerSandbox, tmp_path: Path, code: str
) -> None:
    result = _gate(sandbox, tmp_path, "execute", code)

    line = gate_line(result)
    assert not result.passed
    assert len(line) < 16000
    assert json.loads(line)["gate"] == "execute"
