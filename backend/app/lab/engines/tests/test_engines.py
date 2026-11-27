import subprocess
import sys
import uuid
from collections.abc import Generator
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.errors import NotFoundError
from app.core.sessions import SESSION_COOKIE, create_session
from app.lab.engines.builtin import build_registry
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import (
    GenerationRequest,
    InferenceEngine,
    TokenEvent,
    TokenLogprob,
)
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.registry import EngineRegistry
from conftest import FakeSessionStore

BACKEND = Path(__file__).resolve().parents[4]


def _caps(**overrides: object) -> EngineCapabilities:
    values: dict[str, object] = {
        "weight_formats": frozenset({"AWQ", "GPTQ"}),
        "kv_cache_types": frozenset({"fp8", "f16"}),
        "min_gpu_arch": {"AWQ": (7, 5)},
        "max_token_probabilities": 5,
        "supports_tool_calls": True,
    }
    values.update(overrides)
    return EngineCapabilities(**values)  # type: ignore[arg-type] # test builds kwargs from a dict


class FakeEngine:
    """Behaves like an adapter: yields events and records that it was closed."""

    def __init__(self, model: str, context: int) -> None:
        self.model = model
        self.context = context
        self.closed = False

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        for word in request.prompt.split()[: request.max_tokens]:
            yield TokenEvent(text=word, logprobs=(TokenLogprob(word, -0.5),))

    def close(self) -> None:
        self.closed = True


def _fake_factory(model: str, context: int) -> InferenceEngine:
    return FakeEngine(model, context)


# capabilities


def test_capabilities_given_no_overhead_defaults_to_one_gibibyte() -> None:
    assert _caps().memory_overhead_bytes == 1024**3


def test_capabilities_is_immutable() -> None:
    caps = _caps()
    with pytest.raises(FrozenInstanceError):
        caps.max_token_probabilities = 9  # type: ignore[misc] # proving it is frozen


@pytest.mark.parametrize(
    "overrides",
    [
        {"memory_overhead_bytes": -1},
        {"max_token_probabilities": -1},
        {"weight_formats": frozenset()},
        {"min_gpu_arch": {"GGUF": (8, 0)}},  # not a declared weight format
    ],
    ids=["overhead", "probabilities", "no_formats", "arch_of_unknown_format"],
)
def test_capabilities_given_invalid_declaration_raises(
    overrides: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        _caps(**overrides)


# registry


def test_registry_given_specs_lists_them_sorted_by_name_then_version() -> None:
    registry = EngineRegistry()
    registry.register(EngineSpec("vllm", "0.6.0", _caps()))
    registry.register(EngineSpec("llama.cpp", "2", _caps()))
    registry.register(EngineSpec("llama.cpp", "1", _caps()))

    assert [(s.name, s.version) for s in registry.specs()] == [
        ("llama.cpp", "1"),
        ("llama.cpp", "2"),
        ("vllm", "0.6.0"),
    ]


def test_registry_given_duplicate_name_and_version_raises() -> None:
    registry = EngineRegistry()
    registry.register(EngineSpec("vllm", "1", _caps()))

    with pytest.raises(ValueError):
        registry.register(EngineSpec("vllm", "1", _caps()))


def test_registry_create_given_factory_returns_a_working_engine() -> None:
    registry = EngineRegistry()
    registry.register(EngineSpec("fake", "1", _caps()))
    registry.register_factory("fake", _fake_factory)

    engine = registry.create("fake", "models/m.gguf", 4096)

    assert registry.is_installed("fake")
    tokens = [e.text for e in engine.stream(GenerationRequest("a b c", max_tokens=2))]
    assert tokens == ["a", "b"]
    engine.close()
    assert isinstance(engine, FakeEngine) and engine.closed
    assert (engine.model, engine.context) == ("models/m.gguf", 4096)


def test_registry_create_given_unknown_engine_raises_engine_not_found() -> None:
    with pytest.raises(NotFoundError) as error:
        EngineRegistry().create("nope", "m", 1)

    assert error.value.code == "engine_not_found"


def test_registry_create_given_spec_without_factory_raises_not_installed() -> None:
    registry = EngineRegistry()
    registry.register(EngineSpec("fake", "1", _caps()))

    assert not registry.is_installed("fake")
    with pytest.raises(EngineNotInstalledError) as error:
        registry.create("fake", "m", 1)
    assert error.value.code == "engine_not_installed"
    assert error.value.status == 409


def test_registry_register_factory_given_unknown_engine_raises() -> None:
    with pytest.raises(NotFoundError):
        EngineRegistry().register_factory("nope", _fake_factory)


def test_stream_closed_early_runs_the_adapter_cleanup() -> None:
    cleaned: list[bool] = []

    class Streaming:
        def stream(
            self, request: GenerationRequest
        ) -> Generator[TokenEvent, None, None]:
            try:
                while True:
                    yield TokenEvent("x")
            finally:
                cleaned.append(True)

        def close(self) -> None:
            return None

    events = Streaming().stream(GenerationRequest("p", max_tokens=100))
    next(events)
    events.close()  # how a caller cancels

    assert cleaned == [True]


# built-in registry


def test_build_registry_declares_llama_cpp_without_an_adapter_yet() -> None:
    registry = build_registry()

    [spec] = [s for s in registry.specs() if s.name == "llama.cpp"]
    assert "Q4_K_M" in spec.capabilities.weight_formats
    assert spec.capabilities.memory_overhead_bytes == 1024**3
    assert not registry.is_installed("llama.cpp")


def test_importing_the_engine_layer_loads_no_inference_library() -> None:
    code = (
        "import sys, app.lab.engines.builtin as b; b.build_registry();"
        "libs = ('llama_cpp', 'torch', 'vllm', 'transformers');"
        "bad = [m for m in libs if m in sys.modules];"
        "sys.exit(','.join(bad) or 0)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND,  # `-c` puts the working directory on sys.path
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr


# endpoint


@pytest.fixture
def logged_in(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> FlaskClient:
    client.set_cookie(SESSION_COOKIE, create_session(session_store, uuid.uuid4()))
    return client


def test_list_engines_given_session_returns_declared_capabilities(
    app: Flask, logged_in: FlaskClient
) -> None:
    registry = EngineRegistry()
    registry.register(EngineSpec("vllm", "0.6.0", _caps()))
    app.extensions["lab_engines"] = registry

    response = logged_in.get("/api/lab/engines")

    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == 1
    assert body["items"][0] == {
        "name": "vllm",
        "version": "0.6.0",
        "installed": False,
        "memoryOverheadBytes": 1024**3,
        "weightFormats": ["AWQ", "GPTQ"],
        "kvCacheTypes": ["f16", "fp8"],
        "minGpuArch": {"AWQ": "7.5"},
        "maxTokenProbabilities": 5,
        "supportsToolCalls": True,
        "cudaGraphs": False,
    }


def test_list_engines_given_real_app_includes_llama_cpp(
    logged_in: FlaskClient,
) -> None:
    body = logged_in.get("/api/lab/engines").get_json()

    assert "llama.cpp" in [e["name"] for e in body["items"]]


def test_list_engines_given_installed_adapter_marks_it_installed(
    app: Flask, logged_in: FlaskClient
) -> None:
    registry = EngineRegistry()
    registry.register(EngineSpec("fake", "1", _caps()))
    registry.register_factory("fake", _fake_factory)
    app.extensions["lab_engines"] = registry

    assert logged_in.get("/api/lab/engines").get_json()["items"][0]["installed"] is True


def test_list_engines_given_no_session_returns_401(client: FlaskClient) -> None:
    response = client.get("/api/lab/engines")

    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


def test_list_engines_given_unknown_machine_returns_404(
    logged_in: FlaskClient,
) -> None:
    response = logged_in.get(f"/api/lab/engines?machineId={uuid.uuid4()}")

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "machine_not_found"


def test_list_engines_given_local_machine_id_returns_200(
    logged_in: FlaskClient,
) -> None:
    response = logged_in.get(
        "/api/lab/engines?machineId=00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 200


def test_list_engines_given_bad_machine_id_returns_422(logged_in: FlaskClient) -> None:
    assert logged_in.get("/api/lab/engines?machineId=abc").status_code == 422
