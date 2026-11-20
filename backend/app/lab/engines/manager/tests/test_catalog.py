"""The catalog is the only source of downloads: it is validated strictly."""

import copy

import pytest

from app.lab.engines.manager.catalog import parse_catalog
from app.lab.engines.manager.domain import Provider
from app.lab.engines.manager.errors import InvalidCatalogError

SHA = "a" * 64
URL = "https://github.com/ggml-org/llama.cpp/releases/download/b1/llama-b1-linux.zip"
TEMPLATE = ["--model", "{model_path}", "--port", "{port}"]

GITHUB: dict[str, object] = {
    "id": "llama.cpp",
    "name": "llama.cpp",
    "provider": "github",
    "version": "b1",
    "supportedFormats": ["gguf"],
    "launchArgsTemplate": TEMPLATE,
    "healthEndpoint": "/health",
    "apiStyle": "llama_cpp",
    "assets": {"linux-x86_64": {"url": URL, "sha256": SHA, "executable": "bin/srv"}},
}
UV: dict[str, object] = {
    "id": "vllm",
    "name": "vLLM",
    "provider": "uv",
    "version": "0.6.3",
    "supportedFormats": ["safetensors"],
    "launchArgsTemplate": TEMPLATE,
    "healthEndpoint": "/health",
    "apiStyle": "openai",
    "packages": ["vllm==0.6.3"],
    "executable": "vllm",
}
DOCKER: dict[str, object] = {
    "id": "llama-docker",
    "name": "llama.cpp Docker",
    "provider": "docker",
    "version": "server",
    "supportedFormats": ["gguf"],
    "launchArgsTemplate": TEMPLATE,
    "healthEndpoint": "/health",
    "apiStyle": "llama_cpp",
    "image": "ghcr.io/ggml-org/llama.cpp:server",
}


def _catalog(*entries: dict[str, object]) -> dict[str, object]:
    return {"version": 1, "engines": [copy.deepcopy(e) for e in entries]}


def test_parse_catalog_given_the_three_remote_providers_returns_entries_by_id() -> None:
    result = parse_catalog(_catalog(GITHUB, UV, DOCKER))

    assert set(result) == {"llama.cpp", "vllm", "llama-docker"}
    assert result["llama.cpp"].provider is Provider.GITHUB
    assert result["llama.cpp"].assets["linux-x86_64"].sha256 == SHA
    assert result["vllm"].packages == ("vllm==0.6.3",)
    assert result["llama-docker"].image == "ghcr.io/ggml-org/llama.cpp:server"


def test_parse_catalog_given_no_engines_returns_empty() -> None:
    assert parse_catalog({"version": 1, "engines": []}) == {}


def _with(entry: dict[str, object], **changes: object) -> dict[str, object]:
    return {**copy.deepcopy(entry), **changes}


@pytest.mark.parametrize(
    "broken",
    [
        "not an object",
        {"version": 2, "engines": []},
        {"version": 1},
        _catalog(_with(GITHUB, id="Bad Id")),
        _catalog(_with(GITHUB, provider="local")),  # local is never in a catalog
        _catalog(_with(GITHUB, provider="ftp")),
        _catalog(_with(GITHUB, apiStyle="soap")),
        _catalog(_with(GITHUB, launchArgsTemplate=["--x", "{shell}"])),
        _catalog(_with(GITHUB, supportedFormats=[])),
        _catalog(_with(GITHUB, healthEndpoint="health")),
        _catalog(_with(GITHUB, extra="field")),
        _catalog(_with(GITHUB, assets={})),
        _catalog(
            _with(
                GITHUB,
                assets={
                    "linux-x86_64": {
                        "url": "http://github.com/a/b/releases/download/x/y.zip",
                        "sha256": SHA,
                        "executable": "x",
                    }
                },
            )
        ),
        _catalog(
            _with(
                GITHUB,
                assets={
                    "linux-x86_64": {
                        "url": "https://evil.example.com/a/b/releases/download/x/y.zip",
                        "sha256": SHA,
                        "executable": "x",
                    }
                },
            )
        ),
        _catalog(
            _with(
                GITHUB,
                assets={
                    "linux-x86_64": {"url": URL, "sha256": "xyz", "executable": "x"}
                },
            )
        ),
        _catalog(
            _with(
                GITHUB,
                assets={
                    "linux-x86_64": {"url": URL, "sha256": SHA, "executable": "../x"}
                },
            )
        ),
        _catalog(_with(UV, packages=["vllm"])),  # not pinned
        _catalog(_with(UV, packages=["vllm==1; rm -rf /"])),
        _catalog(_with(UV, packages=[])),
        _catalog(_with(UV, executable="a/b")),
        _catalog(_with(DOCKER, image="")),
        _catalog(_with(DOCKER, image="evil image; rm")),
        _catalog(GITHUB, GITHUB),  # duplicate id
    ],
)
def test_parse_catalog_given_a_malformed_catalog_raises(broken: object) -> None:
    with pytest.raises(InvalidCatalogError):
        parse_catalog(broken)
