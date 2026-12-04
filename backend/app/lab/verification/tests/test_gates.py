"""P7.2: the gates and `run_gates`, with a fake sandbox (nothing runs for real)."""

import json
import os
import threading
import time
from pathlib import Path

import pytest

from app.core.errors import ServiceUnavailableError
from app.core.jobs.runner import JobFailure
from app.lab.sandbox.service import SandboxResult
from app.lab.verification import service
from app.lab.verification.gates import (
    GATES,
    LINT_TIMEOUT_S,
    START_UP_ALLOWANCE_S,
    GateContext,
    GateResult,
    SyntaxGate,
)
from app.lab.verification.service import (
    LOG_LINE_MAX,
    MESSAGE_MAX_CHARS,
    STALE_WORKDIR_S,
    WORKDIRS,
    attempt_line,
    gate_line,
    run_gates,
    sweep_stale_workdirs,
    sweep_stale_workdirs_once,
)
from app.lab.verification.tests.fakes import CANCELLED, FakeSandbox


def _syntax(language: str, code: str, tmp_path: Path) -> tuple[bool, str]:
    ctx = GateContext(language, code, tmp_path, FakeSandbox(), 10)  # type: ignore[arg-type]
    result = SyntaxGate().check(ctx)
    assert result.gate == "syntax"
    return result.passed, result.message


# --- syntax gate (pure) ----------------------------------------------------


def test_syntax_gate_given_valid_python_passes(tmp_path: Path) -> None:
    assert _syntax("python", "def f(x):\n    return x + 1\n", tmp_path)[0]


def test_syntax_gate_given_invalid_python_fails_with_the_line(tmp_path: Path) -> None:
    passed, message = _syntax("python", "x = 1\ndef f(:\n", tmp_path)

    assert not passed
    assert "line 2" in message


def test_syntax_gate_given_valid_json_passes(tmp_path: Path) -> None:
    assert _syntax("json", '{"a": [1, 2, null]}', tmp_path)[0]


def test_syntax_gate_given_invalid_json_fails(tmp_path: Path) -> None:
    passed, message = _syntax("json", '{"a": 1,}', tmp_path)

    assert not passed
    assert "line 1" in message


def test_syntax_gate_given_20000_characters_of_python_passes(tmp_path: Path) -> None:
    code = ("x = 1\n" * 3334)[:19999] + "\n"
    assert len(code) == 20000

    assert _syntax("python", code, tmp_path)[0]


def test_syntax_gate_given_more_than_20000_characters_fails(tmp_path: Path) -> None:
    passed, message = _syntax("python", "x = 1\n" * 3334, tmp_path)

    assert not passed
    assert "20000" in message


def test_syntax_gate_given_blank_code_fails(tmp_path: Path) -> None:
    assert not _syntax("python", "  \n", tmp_path)[0]


def test_syntax_gate_given_deep_nesting_fails_without_crashing(tmp_path: Path) -> None:
    assert not _syntax("json", "[" * 15000 + "]" * 15000, tmp_path)[0]


def test_run_gates_given_dangerous_python_only_parses_it_and_runs_nothing(
    tmp_path: Path,
) -> None:
    marker = tmp_path / "pwned"
    code = (
        f"__import__('os').system('echo x > {marker.as_posix()}')\n"
        f"open({str(marker)!r}, 'w').write('x')\n"
    )
    sandbox = FakeSandbox()

    results = run_gates(sandbox, tmp_path / "data", "python", code, ["syntax"], 10)

    assert [(r.gate, r.passed) for r in results] == [("syntax", True)]
    assert sandbox.calls == []
    assert not marker.exists()


# --- lint and execute: the argv and limits they hand to the sandbox --------


def test_run_gates_given_lint_runs_ruff_isolated_on_the_code_file(
    tmp_path: Path,
) -> None:
    sandbox = FakeSandbox()

    results = run_gates(sandbox, tmp_path, "python", "print(1)\n", ["lint"], 10)

    assert [(r.gate, r.passed) for r in results] == [("lint", True)]
    (call,) = sandbox.calls
    assert call.argv == [
        "timeout",
        "-s",
        "KILL",
        "40",  # backstop: the 30 s lint limit plus 10 s, inside the container
        "ruff",
        "check",
        "--no-cache",
        "--isolated",
        "--ignore-noqa",  # file-level noqa in the code must not pass the gate
        "--extend-ignore",
        "EXE001,EXE002",  # the mount sets the file mode, not the code
        "/work/main.py",
    ]
    assert call.code_seen == "print(1)\n"
    assert call.limits is not None
    assert call.limits.timeout_s == LINT_TIMEOUT_S
    assert not call.limits.writable


def test_run_gates_given_execute_runs_python_with_the_start_up_allowance(
    tmp_path: Path,
) -> None:
    sandbox = FakeSandbox()

    run_gates(sandbox, tmp_path, "python", "print(1)\n", ["execute"], 7)

    (call,) = sandbox.calls
    # backstop inside the container: host limit (7 + 5) plus 10 s
    assert call.argv == ["timeout", "-s", "KILL", "22", "python", "/work/main.py"]
    assert call.limits is not None
    assert call.limits.timeout_s == 7 + START_UP_ALLOWANCE_S
    assert not call.limits.writable


def test_run_gates_given_a_lint_failure_reports_ruff_output(tmp_path: Path) -> None:
    ruff_out = "main.py:1:8: F401 [*] `os` imported but unused\nFound 1 error.\n"
    sandbox = FakeSandbox(
        results={
            "ruff": SandboxResult(1, ruff_out, "", timed_out=False, truncated=False)
        }
    )

    (result,) = run_gates(sandbox, tmp_path, "python", "import os\n", ["lint"], 10)

    assert not result.passed
    assert "F401" in result.message


def test_run_gates_given_a_timeout_fails_and_says_so(tmp_path: Path) -> None:
    sandbox = FakeSandbox(
        results={"python": SandboxResult(-1, "", "", timed_out=True, truncated=False)}
    )

    (result,) = run_gates(
        sandbox, tmp_path, "python", "while True: pass\n", ["execute"], 2
    )

    assert not result.passed
    assert "timed out" in result.message


def test_run_gates_given_exit_zero_but_timed_out_flag_still_fails(
    tmp_path: Path,
) -> None:
    sandbox = FakeSandbox(
        results={"python": SandboxResult(0, "", "", timed_out=True, truncated=False)}
    )

    (result,) = run_gates(sandbox, tmp_path, "python", "pass\n", ["execute"], 2)

    assert not result.passed


def test_run_gates_given_truncated_output_says_so(tmp_path: Path) -> None:
    sandbox = FakeSandbox(
        results={
            "python": SandboxResult(0, "x" * 10, "", timed_out=False, truncated=True)
        }
    )

    (result,) = run_gates(sandbox, tmp_path, "python", "print('x')\n", ["execute"], 2)

    assert result.passed
    assert "truncated" in result.message


def test_run_gates_given_a_non_zero_exit_fails_with_the_exit_code(
    tmp_path: Path,
) -> None:
    sandbox = FakeSandbox(
        results={
            "python": SandboxResult(3, "", "boom", timed_out=False, truncated=False)
        }
    )

    (result,) = run_gates(
        sandbox, tmp_path, "python", "raise SystemExit(3)\n", ["execute"], 2
    )

    assert not result.passed
    assert "3" in result.message
    assert "boom" in result.message


def test_run_gates_given_a_huge_output_cuts_the_message_at_4000(tmp_path: Path) -> None:
    sandbox = FakeSandbox(
        results={
            "python": SandboxResult(1, "y" * 9000, "", timed_out=False, truncated=False)
        }
    )

    (result,) = run_gates(sandbox, tmp_path, "python", "pass\n", ["execute"], 2)

    assert MESSAGE_MAX_CHARS == 4000
    assert len(result.message) <= 4000


# --- order, first failure, workdir -----------------------------------------


def test_run_gates_given_gates_in_any_order_runs_syntax_lint_execute(
    tmp_path: Path,
) -> None:
    sandbox = FakeSandbox()

    results = run_gates(
        sandbox, tmp_path, "python", "print(1)\n", ["execute", "syntax", "lint"], 5
    )

    assert [r.gate for r in results] == ["syntax", "lint", "execute"]
    assert [c.command for c in sandbox.calls] == ["ruff", "python"]


def test_run_gates_given_a_syntax_failure_stops_before_the_sandbox(
    tmp_path: Path,
) -> None:
    sandbox = FakeSandbox()

    results = run_gates(
        sandbox, tmp_path, "python", "def (:\n", ["syntax", "lint", "execute"], 5
    )

    assert [(r.gate, r.passed) for r in results] == [("syntax", False)]
    assert sandbox.calls == []


def test_run_gates_given_a_lint_failure_does_not_execute(tmp_path: Path) -> None:
    sandbox = FakeSandbox(
        results={"ruff": SandboxResult(1, "F401", "", timed_out=False, truncated=False)}
    )

    results = run_gates(
        sandbox, tmp_path, "python", "import os\n", ["lint", "execute"], 5
    )

    assert [(r.gate, r.passed) for r in results] == [("lint", False)]
    assert [c.command for c in sandbox.calls] == ["ruff"]


def test_run_gates_uses_a_fresh_workdir_under_the_data_dir_and_deletes_it(
    tmp_path: Path,
) -> None:
    sandbox = FakeSandbox()

    run_gates(sandbox, tmp_path, "python", "print(1)\n", ["lint"], 5)
    run_gates(sandbox, tmp_path, "python", "print(2)\n", ["lint"], 5)

    first, second = (c.workdir for c in sandbox.calls)
    assert first != second
    assert first.resolve().is_relative_to(tmp_path.resolve())
    assert first.resolve() != tmp_path.resolve()
    assert not first.exists()
    assert not second.exists()


def test_run_gates_given_a_failing_gate_still_deletes_the_workdir(
    tmp_path: Path,
) -> None:
    sandbox = FakeSandbox(
        results={"python": SandboxResult(1, "", "", timed_out=False, truncated=False)}
    )

    run_gates(sandbox, tmp_path, "python", "pass\n", ["execute"], 5)

    assert not sandbox.calls[0].workdir.exists()


def test_run_gates_given_the_sandbox_raises_deletes_the_workdir_and_fails_the_job(
    tmp_path: Path,
) -> None:
    class Broken(FakeSandbox):
        def run(self, *args: object, **kwargs: object) -> SandboxResult:
            self.seen = Path(str(args[1]))
            raise ServiceUnavailableError("sandbox_image_missing", "no image")

    sandbox = Broken()

    with pytest.raises(JobFailure) as failure:
        run_gates(sandbox, tmp_path, "python", "pass\n", ["execute"], 5)

    assert failure.value.code == "sandbox_unavailable"
    assert not sandbox.seen.exists()


def test_run_gates_given_a_planted_symlink_does_not_follow_it(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("host file", encoding="utf-8")
    secret = outside / "secret.txt"
    secret.write_text("TOP-SECRET-HOST-DATA", encoding="utf-8")

    def plant(workdir: Path) -> None:
        os.symlink(outside, workdir / "link", target_is_directory=True)
        (workdir / "main.py").unlink()
        os.symlink(secret, workdir / "main.py")

    sandbox = FakeSandbox(
        results={"python": SandboxResult(1, "", "", timed_out=False, truncated=False)},
        during_run=plant,
    )

    results = run_gates(sandbox, tmp_path / "data", "python", "pass\n", ["execute"], 5)

    assert (outside / "keep.txt").read_text(encoding="utf-8") == "host file"
    assert secret.exists()
    assert all("TOP-SECRET" not in r.message for r in results)
    assert not sandbox.calls[0].workdir.exists()


def test_gates_registry_has_the_three_gates_by_name() -> None:
    assert set(GATES) == {"syntax", "lint", "execute"}


# --- cancel ----------------------------------------------------------------


def test_run_gates_hands_should_cancel_to_every_sandbox_run(tmp_path: Path) -> None:
    sandbox = FakeSandbox()

    def never() -> bool:
        return False

    run_gates(sandbox, tmp_path, "python", "print(1)\n", ["lint", "execute"], 5, never)

    assert [c.should_cancel for c in sandbox.calls] == [never, never]


def test_run_gates_given_a_cancelled_run_fails_the_gate_and_stops(
    tmp_path: Path,
) -> None:
    sandbox = FakeSandbox(results={"ruff": CANCELLED})

    results = run_gates(
        sandbox, tmp_path, "python", "print(1)\n", ["lint", "execute"], 5, lambda: True
    )

    assert [(r.gate, r.passed) for r in results] == [("lint", False)]
    assert "cancelled" in results[0].message
    assert len(sandbox.calls) == 1
    assert not sandbox.calls[0].workdir.exists()


# --- log lines stay valid JSON under 16000 characters ------------------------------

HOSTILE = [chr(1) * 4000, "\ufffd" * 4000, '"' * 4000, "\\" * 4000]


@pytest.mark.parametrize(
    "text", HOSTILE, ids=["ctrl", "replacement", "quote", "backslash"]
)
def test_gate_line_given_hostile_output_stays_valid_json_under_the_limit(
    text: str,
) -> None:
    line = gate_line(GateResult("execute", False, text))

    parsed = json.loads(line)
    assert len(line) <= LOG_LINE_MAX < 16000
    assert parsed["gate"] == "execute"
    assert text.startswith(parsed["message"])


def test_gate_line_given_plain_output_keeps_it_whole() -> None:
    line = gate_line(GateResult("lint", True, "é ok"))

    assert json.loads(line) == {"gate": "lint", "passed": True, "message": "é ok"}
    assert "é" in line  # written as-is, not escaped


@pytest.mark.parametrize(
    "text", HOSTILE, ids=["ctrl", "replacement", "quote", "backslash"]
)
def test_attempt_line_given_three_hostile_messages_stays_valid_json(text: str) -> None:
    results = [
        GateResult("syntax", True, text),
        GateResult("lint", True, text),
        GateResult("execute", False, text),
    ]

    line = attempt_line(2, 0.4, results)

    parsed = json.loads(line)
    assert len(line) <= LOG_LINE_MAX
    assert parsed["attempt"] == 2
    assert [g["gate"] for g in parsed["gates"]] == ["syntax", "lint", "execute"]


# --- leftover workdirs -----------------------------------------------------------


def _aged(path: Path, seconds: float) -> None:
    old = time.time() - seconds
    os.utime(path, (old, old))


def test_sweep_removes_only_stale_uuid_named_directories(tmp_path: Path) -> None:
    root = tmp_path / WORKDIRS
    stale, fresh, other = root / ("a" * 32), root / ("b" * 32), root / "keep-me"
    for folder in (stale, fresh, other):
        folder.mkdir(parents=True)
        (folder / "main.py").write_text("x", encoding="utf-8")
    loose = root / ("c" * 32)
    loose.write_text("a file, not a directory", encoding="utf-8")
    for path in (stale, other, loose):
        _aged(path, STALE_WORKDIR_S + 60)
    _aged(fresh, STALE_WORKDIR_S - 60)

    sweep_stale_workdirs(tmp_path, time.time())

    assert not stale.exists()
    assert fresh.is_dir()
    assert other.is_dir()
    assert loose.is_file()


def test_sweep_given_a_stale_symlink_does_not_follow_it(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "host.txt").write_text("host file", encoding="utf-8")
    root = tmp_path / "data" / WORKDIRS
    root.mkdir(parents=True)
    link = root / ("d" * 32)
    os.symlink(outside, link, target_is_directory=True)
    _aged(outside, STALE_WORKDIR_S + 60)

    sweep_stale_workdirs(tmp_path / "data", time.time() + 2 * STALE_WORKDIR_S)

    assert (outside / "host.txt").read_text(encoding="utf-8") == "host file"


def test_sweep_given_no_workdirs_folder_does_nothing(tmp_path: Path) -> None:
    sweep_stale_workdirs(tmp_path, time.time())

    assert not (tmp_path / WORKDIRS).exists()


def test_sweep_once_runs_only_at_the_first_call_of_the_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "_SWEPT", threading.Event())
    root = tmp_path / WORKDIRS
    first, second = root / ("e" * 32), root / ("f" * 32)
    first.mkdir(parents=True)

    sweep_stale_workdirs_once(tmp_path, clock=lambda: time.time() + 2 * STALE_WORKDIR_S)
    second.mkdir()
    sweep_stale_workdirs_once(tmp_path, clock=lambda: time.time() + 2 * STALE_WORKDIR_S)

    assert not first.exists()
    assert second.is_dir()
