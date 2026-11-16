import itertools
import json
import socket
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.fit.local_llm.capabilities import ENGINE_NAME, declare_capabilities
from app.fit.local_llm.client import (
    LlamaCppClient,
    LocalLlm,
    LocalModelUnavailableError,
)


class FakeGrammar:
    def __init__(self, kind: str, source: str) -> None:
        self.kind = kind
        self.source = source

    @classmethod
    def from_string(cls, gbnf: str) -> "FakeGrammar":
        return cls("gbnf", gbnf)

    @classmethod
    def from_json_schema(cls, schema: str) -> "FakeGrammar":
        return cls("json_schema", schema)


class FakeLlama:
    """Stands in for llama_cpp.Llama: records how it was built and called."""

    instances: list["FakeLlama"] = []
    fail_load = False

    def __init__(self, **kwargs: Any) -> None:
        if FakeLlama.fail_load:
            raise ValueError(f"Failed to load model from file: {kwargs['model_path']}")
        self.kwargs = kwargs
        self.calls: list[dict[str, Any]] = []
        FakeLlama.instances.append(self)

    def create_completion(self, prompt: str, **kwargs: Any) -> Any:
        self.calls.append({"prompt": prompt, **kwargs})
        if kwargs.get("stream"):
            return self._stream(kwargs["max_tokens"])
        return {"choices": [{"text": '{"department": "legal"}'}]}

    def _stream(self, n: int) -> Iterator[dict[str, Any]]:
        for i in range(n):
            yield {"choices": [{"text": f"t{i}"}]}


@pytest.fixture
def runtime() -> SimpleNamespace:
    FakeLlama.instances = []
    FakeLlama.fail_load = False
    return SimpleNamespace(Llama=FakeLlama, LlamaGrammar=FakeGrammar)


@pytest.fixture
def model_file(tmp_path: Path) -> Path:
    path = tmp_path / "gemma-2-2b-it-q4_k_m.gguf"
    path.write_bytes(b"GGUF")
    return path


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("the local LLM adapter must not open a network socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def test_client_is_a_local_llm(model_file: Path, runtime: SimpleNamespace) -> None:
    client: LocalLlm = LlamaCppClient(str(model_file), runtime=runtime)
    assert client is not None


def test_client_given_configured_path_loads_that_model_on_cpu_friendly_settings(
    model_file: Path, runtime: SimpleNamespace, no_network: None
) -> None:
    client = LlamaCppClient(str(model_file), runtime=runtime)

    client.generate("hello", max_tokens=8)

    (llama,) = FakeLlama.instances
    assert llama.kwargs["model_path"] == str(model_file)
    assert llama.kwargs["n_ctx"] <= 2048  # keeps the 2B Q4_K_M footprint near 1.6 GB
    assert llama.kwargs["use_mmap"] is True


def test_client_loads_the_model_once_and_lazily(
    model_file: Path, runtime: SimpleNamespace
) -> None:
    client = LlamaCppClient(str(model_file), runtime=runtime)
    assert FakeLlama.instances == []

    client.generate("a", max_tokens=4)
    client.generate("b", max_tokens=4)

    assert len(FakeLlama.instances) == 1


@pytest.mark.parametrize("make_path", ["missing", "directory"])
def test_client_given_missing_or_unreadable_file_raises_domain_error_without_host_path(
    tmp_path: Path, runtime: SimpleNamespace, make_path: str
) -> None:
    path = tmp_path / "gemma-2-2b-it-q4_k_m.gguf"
    if make_path == "directory":
        path.mkdir()
    client = LlamaCppClient(str(path), runtime=runtime)

    with pytest.raises(LocalModelUnavailableError) as raised:
        client.generate("hello", max_tokens=8)

    assert raised.value.code == "local_model_unavailable"
    assert "gemma-2-2b-it-q4_k_m.gguf" in raised.value.message
    assert str(tmp_path) not in raised.value.message
    assert "FIT_LOCAL_MODEL_PATH" in raised.value.message
    assert FakeLlama.instances == []


def test_client_given_runtime_fails_to_load_raises_domain_error_without_host_path(
    model_file: Path, runtime: SimpleNamespace
) -> None:
    FakeLlama.fail_load = True
    client = LlamaCppClient(str(model_file), runtime=runtime)

    with pytest.raises(LocalModelUnavailableError) as raised:
        client.generate("hello", max_tokens=8)

    assert str(model_file.parent) not in raised.value.message


def test_generate_given_gbnf_grammar_constrains_the_completion(
    model_file: Path, runtime: SimpleNamespace, no_network: None
) -> None:
    client = LlamaCppClient(str(model_file), runtime=runtime)

    text = client.generate("profile", grammar='root ::= "yes" | "no"', max_tokens=16)

    call = FakeLlama.instances[0].calls[0]
    assert text == '{"department": "legal"}'
    assert call["prompt"] == "profile"
    assert call["max_tokens"] == 16
    assert (call["grammar"].kind, call["grammar"].source) == (
        "gbnf",
        'root ::= "yes" | "no"',
    )


def test_generate_given_json_schema_constrains_the_completion(
    model_file: Path, runtime: SimpleNamespace
) -> None:
    schema = {"type": "object", "properties": {"department": {"type": "string"}}}
    client = LlamaCppClient(str(model_file), runtime=runtime)

    client.generate("profile", json_schema=schema, max_tokens=16)

    grammar = FakeLlama.instances[0].calls[0]["grammar"]
    assert grammar.kind == "json_schema"
    assert json.loads(grammar.source) == schema


def test_generate_given_no_constraint_passes_no_grammar(
    model_file: Path, runtime: SimpleNamespace
) -> None:
    client = LlamaCppClient(str(model_file), runtime=runtime)

    client.generate("hi", max_tokens=4)

    assert FakeLlama.instances[0].calls[0]["grammar"] is None


def test_generate_given_both_grammar_and_schema_rejects_the_call(
    model_file: Path, runtime: SimpleNamespace
) -> None:
    client = LlamaCppClient(str(model_file), runtime=runtime)

    with pytest.raises(ValueError, match="grammar or json_schema"):
        client.generate("hi", grammar="root ::= x", json_schema={}, max_tokens=4)


def test_micro_benchmark_streams_128_tokens_and_measures_ttft_and_throughput(
    model_file: Path, runtime: SimpleNamespace, no_network: None
) -> None:
    # start=0.0, first token at 0.5 s, then one tick of 0.01 s per further token
    ticks = itertools.chain([0.0, 0.5], (0.5 + 0.01 * i for i in range(1, 200)))
    client = LlamaCppClient(str(model_file), runtime=runtime, clock=lambda: next(ticks))

    result = client.micro_benchmark("Benchmark prompt")

    call = FakeLlama.instances[0].calls[0]
    assert call["stream"] is True
    assert call["max_tokens"] == 128
    assert result.tokens == 128
    assert result.ttft_s == pytest.approx(0.5)
    # 127 tokens after the first, over 127 * 0.01 s
    assert result.tokens_per_s == pytest.approx(100.0)


def test_declare_capabilities_registers_formats_kv_cache_and_logprobs_per_version() -> (
    None
):
    registry: dict[tuple[str, str], object] = {}

    caps = declare_capabilities(registry, "0.3.2")

    assert registry[(ENGINE_NAME, "0.3.2")] is caps
    assert "Q4_K_M" in caps.gguf_formats
    assert "f16" in caps.kv_cache_types
    assert caps.max_token_probabilities > 0
