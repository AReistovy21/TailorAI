"""P1.11: the same engine is never installed twice at once."""

import threading
import time
from collections.abc import Callable
from pathlib import Path

from app.lab.engines.manager.errors import EngineAlreadyInstalledError
from app.lab.engines.manager.factory import ProviderFactory
from app.lab.engines.manager.manager import EngineManager
from app.lab.engines.manager.tests.engine_manager_fakes import (
    FakeDownloader,
    FakeHost,
    github_entry,
)
from app.lab.engines.manager.tests.test_manager import ARCHIVE, SHA


class _SlowDownloader(FakeDownloader):
    def fetch(
        self,
        url: str,
        dest: Path,
        max_bytes: int,
        should_stop: Callable[[], bool] = lambda: False,
    ) -> None:
        time.sleep(0.3)  # long enough for the second request to arrive meanwhile
        super().fetch(url, dest, max_bytes, should_stop)


def test_install_given_two_simultaneous_requests_installs_once_and_refuses_the_other(
    tmp_path: Path,
) -> None:
    host = FakeHost().host
    downloader = _SlowDownloader(ARCHIVE)
    engines = tmp_path / "engines"
    manager = EngineManager(
        engines,
        tmp_path,
        {"llama.cpp": github_entry(SHA)},
        ProviderFactory(engines, host, downloader, tmp_path),
        host,
    )
    outcomes: list[str] = []

    def install() -> None:
        try:
            manager.install_remote_engine("llama.cpp")
            outcomes.append("installed")
        except EngineAlreadyInstalledError:
            outcomes.append("already")

    threads = [threading.Thread(target=install) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)

    assert sorted(outcomes) == ["already", "installed"]
    assert len(downloader.urls) == 1
    assert [e.id for e in manager.list_installed()] == ["llama.cpp"]
