"""Test helpers: is a pid alive, and wait until a list of pids is gone."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path


def alive(pid: int) -> bool:
    if sys.platform == "win32":  # os.kill(pid, 0) would terminate the process here
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        return str(pid) in out.split()
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def assert_gone(pids: list[int]) -> None:
    deadline = time.monotonic() + 5
    while any(alive(pid) for pid in pids) and time.monotonic() < deadline:
        time.sleep(0.1)
    survivors = [pid for pid in pids if alive(pid)]
    assert not survivors, f"still alive: {survivors} of {pids}"


def assert_pids_gone(pids_file: Path) -> None:
    """The file holds the server's pid and its child's; both must be gone."""
    pids: list[int] = json.loads(pids_file.read_text(encoding="utf-8"))
    assert len(pids) == 2
    assert_gone(pids)
