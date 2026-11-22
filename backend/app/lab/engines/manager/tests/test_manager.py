"""The facade: install, import, list, start and stop engines."""

import hashlib
import time
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from app.lab.engines.manager.catalog import parse_catalog
from app.lab.engines.manager.domain import CatalogEntry, InferenceConfig
from app.lab.engines.manager.errors import (
    EngineNotInCatalogError,
    EngineNotInstalledYetError,
    EngineStartError,
    InvalidLocalEngineError,
    ModelFormatUnsupportedError,
    ModelOutsideFolderError,
    SessionNotFoundError,
)
from app.lab.engines.manager.factory import ProviderFactory
from app.lab.engines.manager.manager import EngineManager
from app.lab.engines.manager.processes import Process
from app.lab.engines.manager.tests.engine_manager_fakes import (
    FakeDownloader,
    FakeHost,
    FakeRunner,
    docker_entry,
    github_entry,
    zip_bytes,
)

ARCHIVE = zip_bytes({"bin/llama-server": b"binary"})
SHA = hashlib.sha256(ARCHIVE).hexdigest()


class FakeProcess:
    def __init__(self, argv: Sequence[str]) -> None:
        self.argv = list(argv)
        self.alive = True
        self.stops = 0

    def is_alive(self) -> bool:
        return self.alive

    def stop(self, grace: float = 5.0) -> None:
        self.stops += 1
        self.alive = False


class Rig:
    def __init__(self, tmp_path: Path, entries: list[CatalogEntry]) -> None:
        self.models = tmp_path.resolve() / "models"  # resolved: the manager compares
        # the only folder /local may import from (the app's data/engines-local)
        self.local = tmp_path.resolve() / "engines-local"
        self.local.mkdir()
        self.logs: list[Callable[[str], None]] = []
        self.health_delay = 0.0
        self.should_stops: list[Callable[[], bool]] = []
        self.models.mkdir()
        (self.models / "m.gguf").write_bytes(b"x")
        self.processes: list[FakeProcess] = []
        self.health_urls: list[str] = []
        self.health_error: Exception | None = None
        self.fake = FakeHost("linux", runner=FakeRunner())
        self.ports = iter(range(9001, 9100))
        engines = tmp_path / "engines"
        catalog = {e.id: e for e in entries}
        self.manager = EngineManager(
            engines,
            self.models,
            catalog,
            ProviderFactory(
                engines, self.fake.host, FakeDownloader(ARCHIVE), self.local
            ),
            self.fake.host,
            launch_fn=self._launch,
            health_fn=self._health,
            port_fn=lambda: next(self.ports),
        )

    def _launch(self, argv: Sequence[str], log: Callable[[str], None]) -> FakeProcess:
        self.logs.append(log)
        process = FakeProcess(argv)
        self.processes.append(process)
        return process

    def _health(
        self,
        url: str,
        process: Process,
        timeout: float,
        should_stop: Callable[[], bool],
    ) -> None:
        self.health_urls.append(url)
        self.should_stops.append(should_stop)
        self.logs[-1]("booting")
        time.sleep(self.health_delay)
        if self.health_error:
            process.stop()
            raise self.health_error


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path, [github_entry(SHA), docker_entry()])


def _installed(rig: Rig) -> None:
    rig.manager.install_remote_engine("llama.cpp", lambda line: None)


def test_install_remote_engine_given_a_catalog_id_installs_and_lists_it(
    rig: Rig,
) -> None:
    engine = rig.manager.install_remote_engine("llama.cpp", lambda line: None)

    assert engine.id == "llama.cpp"
    assert [e.id for e in rig.manager.list_installed()] == ["llama.cpp"]


def test_install_remote_engine_given_an_unknown_id_raises(rig: Rig) -> None:
    with pytest.raises(EngineNotInCatalogError):
        rig.manager.install_remote_engine("nope", lambda line: None)


def test_list_compatible_engines_filters_by_the_model_format(rig: Rig) -> None:
    _installed(rig)

    assert [e.id for e in rig.manager.list_compatible_engines("GGUF")] == ["llama.cpp"]
    assert rig.manager.list_compatible_engines("safetensors") == []


def test_start_engine_launches_on_a_free_port_and_returns_the_openai_url(
    rig: Rig,
) -> None:
    _installed(rig)
    model = str(rig.models / "m.gguf")

    session = rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))

    assert session.base_url == "http://127.0.0.1:9001/v1"
    assert session.port == 9001
    assert rig.health_urls == ["http://127.0.0.1:9001/health"]
    argv = rig.processes[0].argv
    assert argv[0].endswith("llama-server")
    assert argv[1:] == [
        "--host",
        "127.0.0.1",
        "--model",
        model,
        "--port",
        "9001",
    ]


def test_start_engine_given_a_model_outside_the_models_folder_raises(
    rig: Rig, tmp_path: Path
) -> None:
    _installed(rig)
    outside = tmp_path / "secret.gguf"
    outside.write_bytes(b"x")

    with pytest.raises(ModelOutsideFolderError):
        rig.manager.start_engine(
            "llama.cpp", str(outside), InferenceConfig(str(outside), 0)
        )

    assert rig.processes == []


def test_start_engine_given_a_dotdot_path_raises(rig: Rig) -> None:
    _installed(rig)
    sneaky = str(rig.models / ".." / "models" / ".." / "x.gguf")

    with pytest.raises(ModelOutsideFolderError):
        rig.manager.start_engine("llama.cpp", sneaky, InferenceConfig(sneaky, 0))


def test_start_engine_given_a_format_the_engine_lacks_raises(rig: Rig) -> None:
    _installed(rig)
    model = rig.models / "w.safetensors"
    model.write_bytes(b"x")

    with pytest.raises(ModelFormatUnsupportedError):
        rig.manager.start_engine(
            "llama.cpp", str(model), InferenceConfig(str(model), 0)
        )


def test_start_engine_given_an_engine_not_installed_raises(rig: Rig) -> None:
    model = str(rig.models / "m.gguf")

    with pytest.raises(EngineNotInstalledYetError):
        rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))


def test_start_engine_given_an_unhealthy_engine_raises_and_registers_no_session(
    rig: Rig,
) -> None:
    _installed(rig)
    rig.health_error = EngineStartError("never healthy")
    model = str(rig.models / "m.gguf")

    with pytest.raises(EngineStartError):
        rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))

    assert rig.manager.list_sessions() == []
    assert rig.processes[0].stops >= 1


def test_start_engine_twice_stops_the_first_session_to_free_the_vram(rig: Rig) -> None:
    _installed(rig)
    model = str(rig.models / "m.gguf")
    first = rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))

    second = rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))

    assert rig.processes[0].alive is False
    assert [s.id for s in rig.manager.list_sessions()] == [second.id]
    assert first.id != second.id


def test_stop_engine_given_a_session_id_stops_only_that_session(rig: Rig) -> None:
    _installed(rig)
    model = str(rig.models / "m.gguf")
    session = rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))

    rig.manager.stop_engine(session.id)

    assert rig.processes[0].alive is False
    assert rig.manager.list_sessions() == []


def test_stop_engine_given_no_id_stops_everything(rig: Rig) -> None:
    _installed(rig)
    model = str(rig.models / "m.gguf")
    rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))

    rig.manager.stop_engine()

    assert rig.manager.list_sessions() == []
    assert rig.processes[0].alive is False


def test_stop_engine_given_an_unknown_id_raises(rig: Rig) -> None:
    with pytest.raises(SessionNotFoundError):
        rig.manager.stop_engine(uuid.uuid4())


def test_start_engine_given_docker_maps_the_loopback_port_and_stops_the_container(
    rig: Rig,
) -> None:
    rig.manager.install_remote_engine("llama-docker", lambda line: None)
    model = str(rig.models / "m.gguf")

    session = rig.manager.start_engine("llama-docker", model, InferenceConfig(model, 0))

    argv = rig.processes[0].argv
    assert argv[:3] == ["docker", "run", "--rm"]
    assert "127.0.0.1:9001:8080" in argv  # reachable from this machine only
    assert f"{rig.models}:/models:ro" in argv
    assert "/models/m.gguf" in argv  # the path as the container sees it
    assert "0.0.0.0" in argv  # inside the container the server must listen widely
    rig.manager.stop_engine(session.id)
    assert any(call[:2] == ["docker", "stop"] for call in rig.fake.runner.calls)


def test_import_local_engine_registers_a_binary_with_a_preset(
    rig: Rig, tmp_path: Path
) -> None:
    binary = rig.local / "mine" / "server"
    binary.parent.mkdir()
    binary.write_bytes(b"x")
    binary.chmod(0o755)

    engine = rig.manager.import_local_engine(
        str(binary), "My Server", ["gguf"], "llama_cpp"
    )

    assert engine.id == "local-my-server"
    assert engine.executable_path == str(binary)
    assert engine.api_style == "llama_cpp"
    assert "{model_path}" in engine.launch_args_template
    assert [e.id for e in rig.manager.list_compatible_engines("gguf")] == [
        "local-my-server"
    ]


def test_import_local_engine_given_the_custom_preset_uses_the_custom_args(
    rig: Rig, tmp_path: Path
) -> None:
    binary = rig.local / "server"
    binary.write_bytes(b"x")
    binary.chmod(0o755)

    engine = rig.manager.import_local_engine(
        str(binary), "x", ["gguf"], "custom", ["serve", "{model_path}", "{port}"]
    )

    assert engine.launch_args_template == ("serve", "{model_path}", "{port}")


@pytest.mark.parametrize(
    ("name", "formats", "preset", "custom"),
    [
        ("x", ["gguf"], "custom", None),  # custom needs its arguments
        ("x", ["gguf"], "custom", ["{shell}"]),  # unknown placeholder
        ("x", ["gguf"], "soap", None),
        ("x", [], "llama_cpp", None),
        ("   ", ["gguf"], "llama_cpp", None),
    ],
)
def test_import_local_engine_given_invalid_input_raises(
    rig: Rig,
    tmp_path: Path,
    name: str,
    formats: list[str],
    preset: str,
    custom: list[str] | None,
) -> None:
    binary = rig.local / "server"
    binary.write_bytes(b"x")
    binary.chmod(0o755)

    with pytest.raises(InvalidLocalEngineError):
        rig.manager.import_local_engine(str(binary), name, formats, preset, custom)


def test_parse_catalog_is_what_the_manager_is_built_from() -> None:
    assert parse_catalog({"version": 1, "engines": []}) == {}
