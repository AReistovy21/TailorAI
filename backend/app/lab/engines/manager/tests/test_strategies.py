"""Installing an engine: one fixed sequence, four ways to fill it in."""

import hashlib
from pathlib import Path

import pytest

from app.lab.engines.manager.domain import CatalogEntry, InstalledEngine, Provider
from app.lab.engines.manager.errors import (
    ChecksumMismatchError,
    EngineAlreadyInstalledError,
    ExecutableNotFoundError,
    InstallCommandError,
    InvalidLocalEngineError,
    UnsafeArchiveError,
    UnsupportedPlatformError,
)
from app.lab.engines.manager.factory import ProviderFactory
from app.lab.engines.manager.store import read_engine_manifest
from app.lab.engines.manager.strategies import (
    BaseEngineStrategy,
    DockerStrategy,
    GitHubReleaseStrategy,
    LocalBinaryStrategy,
    UvVenvStrategy,
)
from app.lab.engines.manager.tests.engine_manager_fakes import (
    FakeDownloader,
    FakeHost,
    FakeRunner,
    docker_entry,
    github_entry,
    uv_entry,
    zip_bytes,
)

ARCHIVE = zip_bytes({"bin/llama-server": b"binary", "bin/libggml.so": b"lib"})
SHA = hashlib.sha256(ARCHIVE).hexdigest()


def _github(
    tmp_path: Path, data: bytes = ARCHIVE, system: str = "linux"
) -> tuple[GitHubReleaseStrategy, FakeHost, FakeDownloader, Path]:
    engines = tmp_path / "engines"
    fake = FakeHost(system)
    downloader = FakeDownloader(data)
    return (
        GitHubReleaseStrategy(engines, fake.host, downloader),
        fake,
        downloader,
        engines,
    )


def test_install_given_a_github_release_unpacks_it_and_writes_engine_json(
    tmp_path: Path,
) -> None:
    strategy, fake, downloader, engines = _github(tmp_path)

    installed = strategy.install(github_entry(SHA), lambda line: None)

    final = engines / "llama.cpp"
    assert installed.executable_path == str(final / "bin" / "llama-server")
    assert (final / "bin" / "llama-server").read_bytes() == b"binary"
    assert read_engine_manifest(final / "engine.json") == installed
    assert installed.supported_formats == ("gguf",)
    assert installed.provider is Provider.GITHUB
    assert downloader.urls == [github_entry(SHA).assets["linux-x86_64"].url]
    assert ("llama-server", 0o755) in fake.chmods
    assert [p.name for p in engines.iterdir()] == ["llama.cpp"]  # no staging left


def test_install_given_a_wrong_checksum_raises_and_leaves_nothing(
    tmp_path: Path,
) -> None:
    strategy, _, _, engines = _github(tmp_path)

    with pytest.raises(ChecksumMismatchError):
        strategy.install(github_entry("f" * 64), lambda line: None)

    assert not list(engines.iterdir()) or [p.name for p in engines.iterdir()] == [
        ".staging"
    ]
    assert not (engines / "llama.cpp").exists()


def test_install_given_no_build_for_this_platform_raises(tmp_path: Path) -> None:
    strategy, _, downloader, _ = _github(tmp_path)

    with pytest.raises(UnsupportedPlatformError):
        strategy.install(github_entry(SHA, platform="windows-x86_64"), lambda _: None)

    assert downloader.urls == []  # nothing is downloaded for another platform


def test_install_given_a_zip_slip_archive_raises_and_leaves_nothing(
    tmp_path: Path,
) -> None:
    evil = zip_bytes({"bin/llama-server": b"x", "../escape.txt": b"evil"})
    strategy, _, _, engines = _github(tmp_path, evil)

    with pytest.raises(UnsafeArchiveError):
        strategy.install(github_entry(hashlib.sha256(evil).hexdigest()), lambda _: None)

    assert not (tmp_path / "escape.txt").exists()
    assert not (engines / "llama.cpp").exists()


def test_install_given_an_archive_without_the_executable_raises(
    tmp_path: Path,
) -> None:
    data = zip_bytes({"other": b"x"})
    strategy, _, _, engines = _github(tmp_path, data)

    with pytest.raises(ExecutableNotFoundError):
        strategy.install(github_entry(hashlib.sha256(data).hexdigest()), lambda _: None)

    assert not (engines / "llama.cpp").exists()


def test_install_given_an_engine_already_installed_raises(tmp_path: Path) -> None:
    strategy, _, _, _ = _github(tmp_path)
    strategy.install(github_entry(SHA), lambda _: None)

    with pytest.raises(EngineAlreadyInstalledError):
        strategy.install(github_entry(SHA), lambda _: None)


def test_install_given_windows_checks_the_extension_and_clears_the_mark_of_the_web(
    tmp_path: Path,
) -> None:
    data = zip_bytes({"bin/srv.exe": b"x"})
    strategy, fake, _, _ = _github(tmp_path, data, system="windows")
    entry = github_entry(
        hashlib.sha256(data).hexdigest(),
        platform="windows-x86_64",
        executable="bin/srv.exe",
    )

    installed = strategy.install(entry, lambda _: None)

    assert installed.executable_path.endswith("srv.exe")
    assert "srv.exe" in fake.ads_removed


def test_install_runs_the_fixed_sequence_of_steps(tmp_path: Path) -> None:
    steps: list[str] = []

    class Spy(BaseEngineStrategy):
        def validate_spec(self, entry: CatalogEntry) -> None:
            steps.append("validate_spec")

        def fetch(
            self,
            entry: CatalogEntry,
            work: Path,
            log: object,
            should_stop: object,
        ) -> Path | None:
            steps.append("fetch")
            return None

        def verify_checksum(self, entry: CatalogEntry, artifact: Path | None) -> None:
            steps.append("verify_checksum")

        def unpack(
            self, entry: CatalogEntry, artifact: Path | None, work: Path, log: object
        ) -> str:
            steps.append("unpack")
            (work / "srv").write_bytes(b"x")
            return str(self.engines_dir / entry.id / "srv")

        def ensure_executable_permissions(
            self, entry: CatalogEntry, work: Path, executable: str
        ) -> None:
            steps.append("ensure_executable_permissions")

        def write_engine_manifest(
            self, entry: CatalogEntry, work: Path, final: Path, executable: str
        ) -> InstalledEngine:
            steps.append("write_engine_manifest")
            return super().write_engine_manifest(entry, work, final, executable)

    Spy(tmp_path / "engines", FakeHost().host).install(
        github_entry(SHA), lambda _: None
    )

    assert steps == [
        "validate_spec",
        "fetch",
        "verify_checksum",
        "unpack",
        "ensure_executable_permissions",
        "write_engine_manifest",
    ]


def _uv(
    tmp_path: Path, system: str = "linux", returncode: int = 0, create: bool = True
) -> tuple[UvVenvStrategy, FakeRunner, Path]:
    engines = tmp_path / "engines"
    scripts = "Scripts" if system == "windows" else "bin"
    suffix = ".exe" if system == "windows" else ""

    def on_call(call: list[str]) -> None:
        if call[:2] == ["uv", "venv"] and create:
            script = Path(call[2]) / scripts / f"vllm{suffix}"
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_bytes(b"x")

    runner = FakeRunner(returncode, on_call)
    fake = FakeHost(system, runner=runner)
    return UvVenvStrategy(engines, fake.host), runner, engines


def test_install_given_a_uv_engine_builds_a_venv_and_installs_the_pinned_package(
    tmp_path: Path,
) -> None:
    strategy, runner, engines = _uv(tmp_path)

    installed = strategy.install(uv_entry(), lambda _: None)

    venv = engines / "vllm" / "venv"
    assert installed.executable_path == str(venv / "bin" / "vllm")
    assert runner.calls[0][:2] == ["uv", "venv"]
    assert runner.calls[1][:3] == ["uv", "pip", "install"]
    assert runner.calls[1][-1] == "vllm==0.6.3"
    assert (engines / "vllm" / "engine.json").is_file()


def test_install_given_uv_on_windows_looks_for_the_script_in_scripts(
    tmp_path: Path,
) -> None:
    strategy, _, engines = _uv(tmp_path, "windows")

    installed = strategy.install(uv_entry(), lambda _: None)

    assert installed.executable_path.endswith(
        "Scripts\\vllm.exe"
    ) or installed.executable_path.endswith("Scripts/vllm.exe")


def test_install_given_a_failing_uv_raises_and_leaves_nothing(tmp_path: Path) -> None:
    strategy, _, engines = _uv(tmp_path, returncode=1)

    with pytest.raises(InstallCommandError):
        strategy.install(uv_entry(), lambda _: None)

    assert not (engines / "vllm").exists()


def test_install_given_uv_without_the_script_raises(tmp_path: Path) -> None:
    strategy, _, engines = _uv(tmp_path, create=False)

    with pytest.raises(ExecutableNotFoundError):
        strategy.install(uv_entry(), lambda _: None)

    assert not (engines / "vllm").exists()


def test_install_given_a_docker_engine_pulls_the_image(tmp_path: Path) -> None:
    runner = FakeRunner()
    fake = FakeHost(runner=runner)
    strategy = DockerStrategy(tmp_path / "engines", fake.host)

    installed = strategy.install(docker_entry(), lambda _: None)

    assert runner.calls == [["docker", "pull", "ghcr.io/ggml-org/llama.cpp:server"]]
    assert installed.executable_path == "ghcr.io/ggml-org/llama.cpp:server"
    assert fake.chmods == []
    assert (tmp_path / "engines" / "llama-docker" / "engine.json").is_file()


def test_install_given_a_failing_docker_pull_raises(tmp_path: Path) -> None:
    fake = FakeHost(runner=FakeRunner(returncode=1))

    with pytest.raises(InstallCommandError):
        DockerStrategy(tmp_path / "engines", fake.host).install(
            docker_entry(), lambda _: None
        )


def _local_entry(path: Path | str) -> CatalogEntry:
    return CatalogEntry(
        id="local-mybin",
        name="mybin",
        provider=Provider.LOCAL,
        version="local",
        supported_formats=("gguf",),
        launch_args_template=("--model", "{model_path}", "--port", "{port}"),
        health_endpoint="/health",
        api_style="llama_cpp",
        executable=str(path),
    )


def test_install_given_a_local_binary_registers_it_in_place_and_never_changes_permissions(
    tmp_path: Path,
) -> None:
    binary = tmp_path / "mine" / "server"
    binary.parent.mkdir()
    binary.write_bytes(b"x")
    binary.chmod(0o755)
    fake = FakeHost("linux")
    strategy = LocalBinaryStrategy(tmp_path / "engines", fake.host, tmp_path)

    installed = strategy.install(_local_entry(binary), lambda _: None)

    assert installed.executable_path == str(binary)
    assert installed.provider is Provider.LOCAL
    assert fake.chmods == []  # a user's file is never chmodded (could be a key)
    assert (tmp_path / "engines" / "local-mybin" / "engine.json").is_file()
    assert [p.name for p in (tmp_path / "mine").iterdir()] == ["server"]  # not copied


@pytest.mark.parametrize("bad", ["relative/server", "", "missing-absolute"])
def test_install_given_an_invalid_local_path_raises(tmp_path: Path, bad: str) -> None:
    path = str(tmp_path / "nope") if bad == "missing-absolute" else bad
    strategy = LocalBinaryStrategy(tmp_path / "engines", FakeHost().host, tmp_path)

    with pytest.raises(InvalidLocalEngineError):
        strategy.install(_local_entry(path), lambda _: None)


def test_install_given_a_local_directory_raises(tmp_path: Path) -> None:
    strategy = LocalBinaryStrategy(tmp_path / "engines", FakeHost().host, tmp_path)

    with pytest.raises(InvalidLocalEngineError):
        strategy.install(_local_entry(tmp_path), lambda _: None)


def test_provider_factory_returns_the_strategy_of_each_provider(tmp_path: Path) -> None:
    factory = ProviderFactory(
        tmp_path / "engines", FakeHost().host, FakeDownloader(b""), tmp_path
    )

    assert isinstance(factory.for_provider(Provider.GITHUB), GitHubReleaseStrategy)
    assert isinstance(factory.for_provider(Provider.UV), UvVenvStrategy)
    assert isinstance(factory.for_provider(Provider.DOCKER), DockerStrategy)
    assert isinstance(factory.for_provider(Provider.LOCAL), LocalBinaryStrategy)
