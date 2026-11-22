"""P1.23: shared subprocess helpers of the server adapters."""

import io
import json
import os
import socket
import sys
import time
from pathlib import Path

import pytest

from app.lab.engines.process import ProcessTree, free_port, pump
from app.lab.engines.tests.pids import assert_gone, assert_pids_gone

# Starts a sleeping child, writes both pids, then exits: the child is an orphan.
ORPHAN_MAKER = (
    "import json, os, subprocess, sys;"
    "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']);"
    "json.dump([os.getpid(), c.pid], open(sys.argv[1], 'w'))"
)


def _wait_for(path: Path) -> None:
    deadline = time.monotonic() + 10
    while not path.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    time.sleep(0.2)  # let the writer close the file


def test_free_port_returns_a_port_that_can_be_bound() -> None:
    port = free_port("127.0.0.1")

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", port))


def test_pump_sends_each_line_without_its_newline() -> None:
    lines: list[str] = []

    pump(io.StringIO("a\r\nb\n"), lines.append)

    assert lines == ["a", "b"]


def test_stop_kills_a_child_whose_parent_already_exited(tmp_path: Path) -> None:
    pids_file = tmp_path / "pids.json"
    tree = ProcessTree([sys.executable, "-c", ORPHAN_MAKER, str(pids_file)])
    _wait_for(pids_file)
    tree.process.wait(10)

    tree.stop()

    assert_pids_gone(pids_file)


def test_stop_is_idempotent() -> None:
    tree = ProcessTree([sys.executable, "-c", "import time; time.sleep(60)"])

    tree.stop()
    tree.stop()

    assert tree.process.poll() is not None
    assert_gone([tree.process.pid])


def test_the_server_output_reaches_the_pipe() -> None:
    tree = ProcessTree([sys.executable, "-c", "print('ready')"])
    assert tree.process.stdout is not None

    assert tree.process.stdout.read().strip() == "ready"
    tree.stop()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX process group path")
def test_posix_server_leads_its_own_process_group(tmp_path: Path) -> None:
    if sys.platform != "win32":  # tells mypy os.getpgid exists
        pids_file = tmp_path / "pids.json"
        tree = ProcessTree([sys.executable, "-c", ORPHAN_MAKER, str(pids_file)])
        _wait_for(pids_file)
        child = json.loads(pids_file.read_text(encoding="utf-8"))[1]

        assert os.getpgid(tree.process.pid) == tree.process.pid
        assert os.getpgid(child) == tree.process.pid
        tree.stop()
        assert_pids_gone(pids_file)
