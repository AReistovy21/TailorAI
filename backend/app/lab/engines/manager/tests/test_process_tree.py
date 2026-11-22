"""P1.23b: stopping a managed engine session ends the server and all its children."""

import json
import os
import signal
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from app.lab.engines.manager.domain import InferenceConfig
from app.lab.engines.manager.processes import ManagedProcess, Process, launch
from app.lab.engines.manager.processes import wait_healthy as real_wait_healthy
from app.lab.engines.manager.tests.engine_manager_fakes import github_entry
from app.lab.engines.manager.tests.test_manager import SHA, Rig
from app.lab.engines.tests.pids import assert_gone

FAKE = Path(__file__).parents[2] / "tests" / "fake_llama_server.py"
# The fake's child sleeps 60 s: dying later than this means it died by itself.
DEADLINE_S = 15.0


class LiveRig(Rig):
    """The facade of `test_manager`, but the engine is a real fake llama-server."""

    def _launch(  # type: ignore[override]  # a real process instead of FakeProcess
        self, argv: Sequence[str], log: Callable[[str], None]
    ) -> ManagedProcess:
        return launch([sys.executable, str(FAKE), *argv[1:]], log)

    def _health(
        self,
        url: str,
        process: Process,
        timeout: float,
        should_stop: Callable[[], bool],
    ) -> None:
        real_wait_healthy(url, process, 15, should_stop)


@pytest.fixture
def pids_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "pids.json"
    monkeypatch.setenv("FAKE_LLAMA_PIDS_FILE", str(path))
    return path


def _stop_all_promptly(rig: LiveRig, pids: list[int]) -> None:
    started = time.monotonic()
    rig.manager.stop_engine()
    assert_gone(pids)
    assert time.monotonic() - started < DEADLINE_S


def _start(tmp_path: Path) -> LiveRig:
    rig = LiveRig(tmp_path, [github_entry(SHA)])
    rig.manager.install_remote_engine("llama.cpp", lambda line: None)
    model = str(rig.models / "m.gguf")
    rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))
    return rig


def test_stop_engine_ends_the_server_and_its_child(
    tmp_path: Path, pids_file: Path
) -> None:
    rig = _start(tmp_path)

    _stop_all_promptly(rig, json.loads(pids_file.read_text(encoding="utf-8")))


def test_stop_engine_ends_a_child_whose_server_already_died(
    tmp_path: Path, pids_file: Path
) -> None:
    rig = _start(tmp_path)
    server, child = json.loads(pids_file.read_text(encoding="utf-8"))
    os.kill(server, signal.SIGTERM)  # only the server: its child is left behind
    assert_gone([server])

    _stop_all_promptly(rig, [child])
