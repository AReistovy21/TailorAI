"""Fakes and builders shared by the engine manager tests."""

import io
import tarfile
import zipfile
from collections.abc import Callable, Sequence
from pathlib import Path

from app.lab.engines.manager.domain import Asset, CatalogEntry, Provider
from app.lab.engines.manager.host import CommandResult, Host

SHA_ZERO = "0" * 64


class FakeRunner:
    def __init__(
        self,
        returncode: int = 0,
        on_call: Callable[[list[str]], None] | None = None,
    ) -> None:
        self.calls: list[list[str]] = []
        self.returncode = returncode
        self.on_call = on_call

    def __call__(
        self, argv: Sequence[str], timeout: float | None = None
    ) -> CommandResult:
        call = list(argv)
        self.calls.append(call)
        if self.on_call:
            self.on_call(call)
        return CommandResult(self.returncode, "", "")


class FakeHost:
    """A Host that records chmod and Mark-of-the-Web removal instead of doing them."""

    def __init__(
        self,
        system: str = "linux",
        machine: str = "x86_64",
        runner: FakeRunner | None = None,
    ) -> None:
        self.chmods: list[tuple[str, int]] = []
        self.ads_removed: list[str] = []
        self.runner = runner or FakeRunner()
        self.host = Host(
            system,
            machine,
            lambda path, mode: self.chmods.append((path.name, mode)),
            self.runner,
            lambda path: self.ads_removed.append(path.name),
        )


class FakeDownloader:
    """Writes prepared bytes instead of using the network."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.urls: list[str] = []

    def fetch(
        self,
        url: str,
        dest: Path,
        max_bytes: int,
        should_stop: Callable[[], bool] = lambda: False,
    ) -> None:
        self.urls.append(url)
        dest.write_bytes(self.data)


def zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def tar_gz_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def github_entry(
    sha256: str,
    *,
    engine_id: str = "llama.cpp",
    platform: str = "linux-x86_64",
    executable: str = "bin/llama-server",
    url: str = "https://github.com/ggml-org/llama.cpp/releases/download/b1/llama.zip",
) -> CatalogEntry:
    return CatalogEntry(
        id=engine_id,
        name="llama.cpp",
        provider=Provider.GITHUB,
        version="b1",
        supported_formats=("gguf",),
        launch_args_template=("--model", "{model_path}", "--port", "{port}"),
        health_endpoint="/health",
        api_style="llama_cpp",
        assets={platform: Asset(url, sha256, executable)},
    )


def uv_entry() -> CatalogEntry:
    return CatalogEntry(
        id="vllm",
        name="vLLM",
        provider=Provider.UV,
        version="0.6.3",
        supported_formats=("safetensors", "awq", "gptq"),
        launch_args_template=("--model", "{model_path}", "--port", "{port}"),
        health_endpoint="/health",
        api_style="openai",
        packages=("vllm==0.6.3",),
        executable="vllm",
    )


def docker_entry() -> CatalogEntry:
    return CatalogEntry(
        id="llama-docker",
        name="llama.cpp (Docker)",
        provider=Provider.DOCKER,
        version="server",
        supported_formats=("gguf",),
        launch_args_template=("--model", "{model_path}", "--port", "{port}"),
        health_endpoint="/health",
        api_style="llama_cpp",
        image="ghcr.io/ggml-org/llama.cpp:server",
    )
