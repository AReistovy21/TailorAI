"""P1.11 Opus review: log pump, start races, cancel, loopback, local imports."""

import atexit
import io
import sys
import threading
import time
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.lab.engines.manager import wiring
from app.lab.engines.manager.catalog import parse_catalog
from app.lab.engines.manager.domain import (
    CatalogEntry,
    InferenceConfig,
    Provider,
)
from app.lab.engines.manager.errors import (
    EngineStartError,
    InstallCancelledError,
    InvalidCatalogError,
    InvalidLocalEngineError,
)
from app.lab.engines.manager.processes import _pump, _status, launch, wait_healthy
from app.lab.engines.manager.strategies import LocalBinaryStrategy
from app.lab.engines.manager.tests.engine_manager_fakes import (
    FakeHost,
    github_entry,
)
from app.lab.engines.manager.tests.test_engine_catalog import GITHUB, _catalog, _with
from app.lab.engines.manager.tests.test_manager import SHA, Rig


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    rig = Rig(tmp_path, [github_entry(SHA)])
    rig.manager.install_remote_engine("llama.cpp")
    return rig


def _start(rig: Rig, **kwargs: object) -> object:
    model = str(rig.models / "m.gguf")
    return rig.manager.start_engine(
        "llama.cpp",
        model,
        InferenceConfig(model, 0),
        **kwargs,  # type: ignore[arg-type]  # test helper forwards log and should_stop
    )


# --- finding 1: the output pump must never stop reading the pipe ----------------


class _Popen:
    def __init__(self, text: str) -> None:
        self.stdout = io.StringIO(text)


def test_pump_given_a_log_that_fails_keeps_reading_the_pipe() -> None:
    seen: list[str] = []

    def log(line: str) -> None:
        seen.append(line)
        raise RuntimeError("the database went away")

    _pump(_Popen("a\nb\nc\n"), log)  # type: ignore[arg-type]  # a stand-in for Popen

    assert seen == ["a", "b", "c"]


def test_start_engine_forwards_the_boot_output_then_drops_the_rest(rig: Rig) -> None:
    lines: list[str] = []

    _start(rig, log=lines.append)
    rig.logs[-1]("a request line, hours later")

    assert lines == ["booting"]


# --- finding 2: one engine at a time, even when two starts arrive together ------


def test_start_engine_given_two_simultaneous_starts_leaves_one_engine_running(
    rig: Rig,
) -> None:
    rig.health_delay = 0.3
    threads = [threading.Thread(target=_start, args=(rig,)) for _ in range(2)]

    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)

    assert len(rig.manager.list_sessions()) == 1
    assert len(rig.processes) == 2
    assert sum(p.alive for p in rig.processes) == 1


# --- finding 4: cancel ---------------------------------------------------------


def test_start_engine_given_a_cancel_after_the_health_check_stops_the_process(
    rig: Rig,
) -> None:
    with pytest.raises(EngineStartError):
        # the cancel arrives while the engine boots: the health check has run
        _start(rig, should_stop=lambda: bool(rig.health_urls))

    assert rig.manager.list_sessions() == []
    assert not rig.processes[0].alive


def test_start_engine_hands_should_stop_to_the_health_check(rig: Rig) -> None:
    _start(rig, should_stop=lambda: False)

    assert rig.should_stops[-1]() is False


def test_wait_healthy_given_a_cancel_stops_the_process_and_raises() -> None:
    process = launch(
        [sys.executable, "-c", "import time; time.sleep(30)"], lambda line: None
    )
    try:
        with pytest.raises(EngineStartError):
            wait_healthy(
                "http://127.0.0.1:9/health", process, 30, should_stop=lambda: True
            )
        time.sleep(0.2)
        assert not process.is_alive()
    finally:
        process.stop(grace=2)


def test_install_given_a_cancel_installs_nothing(tmp_path: Path) -> None:
    rig = Rig(tmp_path, [github_entry(SHA)])

    with pytest.raises(InstallCancelledError):
        rig.manager.install_remote_engine("llama.cpp", should_stop=lambda: True)

    assert rig.manager.list_installed() == []
    assert not (tmp_path / "engines" / "llama.cpp").exists()


# --- finding 5: loopback only --------------------------------------------------


@pytest.mark.parametrize(
    "template",
    [
        ["--host", "0.0.0.0", "--port", "{port}"],  # noqa: S104
        ["--host=0.0.0.0", "--port", "{port}"],  # noqa: S104
        ["--host", "192.168.1.5", "{port}"],
        ["--host"],
    ],
)
def test_import_local_engine_given_a_non_loopback_host_raises(
    rig: Rig, template: list[str]
) -> None:
    binary = rig.local / "server"
    binary.write_bytes(b"x")
    binary.chmod(0o755)

    with pytest.raises(InvalidLocalEngineError):
        rig.manager.import_local_engine(str(binary), "x", ["gguf"], "custom", template)


def test_import_local_engine_given_a_loopback_host_is_accepted(rig: Rig) -> None:
    binary = rig.local / "server"
    binary.write_bytes(b"x")
    binary.chmod(0o755)

    engine = rig.manager.import_local_engine(
        str(binary), "x", ["gguf"], "custom", ["--host", "127.0.0.1", "{port}"]
    )

    assert engine.id == "local-x"


def test_parse_catalog_given_a_non_loopback_host_raises() -> None:
    entry = _with(GITHUB, launchArgsTemplate=["--host", "0.0.0.0", "{port}"])  # noqa: S104

    with pytest.raises(InvalidCatalogError):
        parse_catalog(_catalog(entry))


# --- finding 3: local imports are confined and never chmodded ------------------


def _local_entry(path: Path) -> CatalogEntry:
    return CatalogEntry(
        id="local-x",
        name="x",
        provider=Provider.LOCAL,
        version="local",
        supported_formats=("gguf",),
        launch_args_template=("{model_path}", "{port}"),
        health_endpoint="/health",
        api_style="llama_cpp",
        executable=str(path),
    )


def _strategy(
    tmp_path: Path, system: str = "linux"
) -> tuple[LocalBinaryStrategy, FakeHost]:
    local = tmp_path / "local"
    local.mkdir(exist_ok=True)
    fake = FakeHost(system)
    return LocalBinaryStrategy(tmp_path / "engines", fake.host, local), fake


def test_install_given_a_local_file_outside_the_local_folder_raises(
    tmp_path: Path,
) -> None:
    strategy, fake = _strategy(tmp_path)
    outside = tmp_path / "id_rsa"
    outside.write_bytes(b"secret")

    with pytest.raises(InvalidLocalEngineError):
        strategy.install(_local_entry(outside), lambda _: None)

    assert fake.chmods == []


def test_install_given_a_dotdot_path_out_of_the_local_folder_raises(
    tmp_path: Path,
) -> None:
    strategy, _ = _strategy(tmp_path)
    outside = tmp_path / "id_rsa"
    outside.write_bytes(b"secret")
    sneaky = tmp_path / "local" / ".." / "id_rsa"

    with pytest.raises(InvalidLocalEngineError):
        strategy.install(_local_entry(sneaky), lambda _: None)


def test_install_given_a_symlink_out_of_the_local_folder_raises(tmp_path: Path) -> None:
    strategy, _ = _strategy(tmp_path)
    outside = tmp_path / "id_rsa"
    outside.write_bytes(b"secret")
    link = tmp_path / "local" / "server"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks need a privilege on this machine")

    with pytest.raises(InvalidLocalEngineError):
        strategy.install(_local_entry(link), lambda _: None)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no execute bit")
def test_install_given_a_local_file_that_is_not_executable_raises_without_chmod(
    tmp_path: Path,
) -> None:
    strategy, fake = _strategy(tmp_path)
    plain = tmp_path / "local" / "notes.txt"
    plain.write_bytes(b"x")
    plain.chmod(0o644)

    with pytest.raises(InvalidLocalEngineError):
        strategy.install(_local_entry(plain), lambda _: None)

    assert fake.chmods == []


def test_install_given_a_windows_local_file_that_is_not_runnable_raises(
    tmp_path: Path,
) -> None:
    strategy, fake = _strategy(tmp_path, "windows")
    plain = tmp_path / "local" / "notes.txt"
    plain.write_bytes(b"x")

    with pytest.raises(InvalidLocalEngineError):
        strategy.install(_local_entry(plain), lambda _: None)

    assert fake.ads_removed == []


def test_install_given_a_windows_local_exe_keeps_its_mark_of_the_web(
    tmp_path: Path,
) -> None:
    strategy, fake = _strategy(tmp_path, "windows")
    exe = tmp_path / "local" / "server.exe"
    exe.write_bytes(b"x")

    strategy.install(_local_entry(exe), lambda _: None)

    assert fake.ads_removed == []  # only the user can decide a file is trusted


# --- finding 7: the health check never follows a redirect ----------------------


class _Redirect(BaseHTTPRequestHandler):
    target = ""

    def do_GET(self) -> None:  # noqa: N802  # stdlib name
        self.send_response(302)
        self.send_header("Location", self.target)
        self.end_headers()

    def log_message(self, *args: object) -> None:
        return


class _Target(BaseHTTPRequestHandler):
    hits = 0

    def do_GET(self) -> None:  # noqa: N802  # stdlib name
        type(self).hits += 1
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args: object) -> None:
        return


def _serve(handler: type[BaseHTTPRequestHandler]) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture
def servers() -> Iterator[tuple[int, int]]:
    target, redirect = _serve(_Target), _serve(_Redirect)
    _Target.hits = 0
    _Redirect.target = f"http://127.0.0.1:{target.server_address[1]}/"
    yield redirect.server_address[1], target.server_address[1]
    for server in (target, redirect):
        server.shutdown()
        server.server_close()


def test_status_given_a_redirect_does_not_follow_it(servers: tuple[int, int]) -> None:
    redirect_port, _ = servers

    status = _status(f"http://127.0.0.1:{redirect_port}/health")

    assert status != 200
    assert _Target.hits == 0


# --- finding 6: engines are stopped when the backend exits ---------------------


def test_build_manager_stops_the_engines_at_exit_and_makes_the_local_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registered: list[Callable[[], object]] = []

    def register(fn: Callable[[], object]) -> Callable[[], object]:
        registered.append(fn)
        return fn

    monkeypatch.setattr(atexit, "register", register)

    manager = wiring.build_manager(tmp_path)

    assert manager.stop_engine in registered
    assert (tmp_path / "engines-local").is_dir()


def test_start_engine_given_a_cancel_while_queued_leaves_the_running_engine(
    rig: Rig,
) -> None:
    rig.health_delay = 0.4
    first = threading.Thread(target=_start, args=(rig,))
    first.start()
    deadline = time.monotonic() + 5
    while not rig.processes and time.monotonic() < deadline:
        time.sleep(0.01)

    with pytest.raises(EngineStartError):
        _start(rig, should_stop=lambda: True)  # cancelled while queued behind `first`
    first.join(10)

    assert len(rig.processes) == 1  # the cancelled start never launched anything
    assert rig.processes[0].alive
    assert len(rig.manager.list_sessions()) == 1
