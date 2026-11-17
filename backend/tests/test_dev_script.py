import subprocess
import sys
import time

from scripts.dev import commands, run_all

QUICK = [sys.executable, "-c", "pass"]
SLEEPER = [sys.executable, "-c", "import time; time.sleep(60)"]


def test_run_all_given_one_process_exiting_stops_the_others() -> None:
    started = time.monotonic()

    processes = run_all([SLEEPER, QUICK])

    assert time.monotonic() - started < 30
    assert all(process.poll() is not None for process in processes)


def test_commands_given_defaults_start_the_profiler_and_the_flask_server() -> None:
    joined = [" ".join(command) for command in commands()]

    assert any("app.lab.hardware.profiler" in line for line in joined)
    assert any("flask" in line and "app.main" in line for line in joined)


def test_run_all_given_no_commands_returns_nothing() -> None:
    assert run_all([]) == []


def test_run_all_returns_the_started_processes() -> None:
    processes = run_all([QUICK])

    assert isinstance(processes[0], subprocess.Popen)
