"""Start the local backend.

Run from `backend/`: `uv run python -m scripts.dev`. Ctrl+C stops it.
"""

import subprocess
import sys
import time

POLL_SECONDS: float = 0.5
STOP_TIMEOUT_SECONDS: float = 10.0


def commands() -> list[list[str]]:
    """One argument list per process, run with the same Python as this script."""
    return [
        [sys.executable, "-m", "flask", "--app", "app.main", "run", "--debug"],
    ]


def run_all(command_lines: list[list[str]]) -> list[subprocess.Popen[bytes]]:
    """Start every command; when one exits or on Ctrl+C, stop the others."""
    processes = [subprocess.Popen(line) for line in command_lines]
    try:
        while processes and all(process.poll() is None for process in processes):
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        pass
    for process in processes:
        process.terminate()
    for process in processes:
        try:
            process.wait(timeout=STOP_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
    return processes


if __name__ == "__main__":
    run_all(commands())
