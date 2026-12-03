"""P7.1: grammar and JSON Schema constrained decoding."""

import json
import re
import sys
import time
from collections.abc import Generator, Iterator
from pathlib import Path
from unittest.mock import ANY

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.errors import UnprocessableError
from app.lab.engines.adapters import openai_compatible
from app.lab.engines.adapters.llama_cpp import llama_cpp_spec
from app.lab.engines.adapters.llama_cpp.engine import LlamaCppEngine
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.engines.registry import EngineRegistry
from app.lab.generation.constraints import Grammar, JsonSchema
from app.lab.generation.service import constrain
from conftest import Login, LoginFactory

FAKE_SERVER = Path(__file__).parents[2] / "engines" / "tests" / "fake_llama_server.py"
REQUEST = GenerationRequest(prompt="hi", max_tokens=8)


def _root(schema: dict[str, object]) -> str:
    return JsonSchema(schema).gbnf().splitlines()[0]


def _spec(supports_grammar: bool) -> EngineSpec:
    return EngineSpec(
        name="fake",
        version="1",
        capabilities=EngineCapabilities(
            weight_formats=frozenset({"gguf"}),
            kv_cache_types=frozenset(),
            min_gpu_arch={},
            max_token_probabilities=0,
            supports_tool_calls=False,
            supports_grammar=supports_grammar,
        ),
    )


# JSON Schema to GBNF: expected roots written by hand.


def test_json_schema_given_required_properties_lists_them_in_order() -> None:
    schema: dict[str, object] = {
        "type": "object",
        "properties": {"name": {"type": "string"}, "age": {"type": "integer"}},
        "required": ["name", "age"],
    }

    assert _root(schema) == (
        r'root ::= "{" ws "\"name\"" ws ":" ws string "," ws '
        r'"\"age\"" ws ":" ws integer "}" ws'
    )


def test_json_schema_given_an_optional_property_after_a_required_one_wraps_it() -> None:
    schema: dict[str, object] = {
        "type": "object",
        "properties": {"name": {"type": "string"}, "age": {"type": "integer"}},
        "required": ["name"],
    }

    assert _root(schema) == (
        r'root ::= "{" ws "\"name\"" ws ":" ws string '
        r'( "," ws "\"age\"" ws ":" ws integer )? "}" ws'
    )


def test_json_schema_given_no_required_property_accepts_any_ordered_subset() -> None:
    schema: dict[str, object] = {
        "type": "object",
        "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
    }

    assert _root(schema) == (
        r'root ::= "{" ws ( "\"a\"" ws ":" ws integer '
        r'( "," ws "\"b\"" ws ":" ws integer )? | '
        r'"\"b\"" ws ":" ws integer )? "}" ws'
    )


def test_json_schema_given_an_empty_object_accepts_only_braces() -> None:
    assert _root({"type": "object", "properties": {}}) == 'root ::= "{" ws "}" ws'


def test_json_schema_given_an_enum_accepts_only_its_json_literals() -> None:
    assert _root({"enum": ["red", "green", 3, True]}) == (
        r'root ::= ( "\"red\"" | "\"green\"" | "3" | "true" ) ws'
    )


def test_json_schema_given_nested_object_and_array_inlines_them() -> None:
    schema: dict[str, object] = {
        "type": "object",
        "properties": {
            "tags": {"type": "array", "items": {"type": "string"}},
            "point": {
                "type": "object",
                "properties": {"x": {"type": "number"}, "ok": {"type": "boolean"}},
                "required": ["x", "ok"],
            },
        },
        "required": ["tags", "point"],
    }

    assert _root(schema) == (
        r'root ::= "{" ws "\"tags\"" ws ":" ws '
        r'"[" ws ( string ( "," ws string )* )? "]" ws "," ws '
        r'"\"point\"" ws ":" ws "{" ws "\"x\"" ws ":" ws number "," ws '
        r'"\"ok\"" ws ":" ws boolean "}" ws "}" ws'
    )


def test_json_schema_given_a_key_with_quotes_escapes_it() -> None:
    schema: dict[str, object] = {
        "type": "object",
        "properties": {'a"b': {"type": "string"}},
        "required": ['a"b'],
    }

    assert _root(schema) == r'root ::= "{" ws "\"a\\\"b\"" ws ":" ws string "}" ws'


def test_json_schema_grammar_defines_every_rule_it_uses() -> None:
    schema: dict[str, object] = {
        "type": "object",
        "properties": {
            "s": {"type": "string"},
            "n": {"type": "number"},
            "i": {"type": "integer"},
            "b": {"type": "boolean"},
        },
        "required": ["s", "n", "i", "b"],
    }

    grammar = JsonSchema(schema).gbnf()

    defined = set(re.findall(r"^([a-z]+) ::=", grammar, re.MULTILINE))
    assert {"root", "ws", "string", "number", "integer", "boolean"} <= defined


def test_json_schema_given_title_and_description_ignores_them() -> None:
    schema: dict[str, object] = {"type": "string", "title": "T", "description": "D"}

    assert _root(schema) == "root ::= string"


@pytest.mark.parametrize(
    "schema",
    [
        pytest.param({"type": "string", "pattern": "^a$"}, id="unsupported keyword"),
        pytest.param({"type": "null"}, id="unsupported type"),
        pytest.param({"type": ["string", "integer"]}, id="type list"),
        pytest.param({}, id="no type and no enum"),
        pytest.param({"type": "array"}, id="array without items"),
        pytest.param({"type": "object"}, id="object without properties"),
        pytest.param(
            {"type": "object", "properties": {}, "required": ["x"]},
            id="required names a missing property",
        ),
        pytest.param({"enum": []}, id="empty enum"),
        pytest.param({"enum": [{"a": 1}]}, id="enum of objects"),
        pytest.param(
            {"type": "object", "properties": {"a": "string"}},
            id="property schema not an object",
        ),
    ],
)
def test_json_schema_given_an_unsupported_schema_raises_constraint_invalid(
    schema: dict[str, object],
) -> None:
    with pytest.raises(UnprocessableError) as caught:
        JsonSchema(schema).gbnf()

    assert caught.value.code == "constraint_invalid"


def test_json_schema_given_too_deep_nesting_raises_constraint_invalid() -> None:
    schema: dict[str, object] = {"type": "string"}
    for _ in range(100):
        schema = {"type": "array", "items": schema}

    with pytest.raises(UnprocessableError) as caught:
        JsonSchema(schema).gbnf()

    assert caught.value.code == "constraint_invalid"


# Raw GBNF.


def test_grammar_given_text_returns_it_unchanged() -> None:
    text = 'root ::= "yes" | "no"'

    assert Grammar(text).gbnf() == text


def test_grammar_given_blank_text_raises_constraint_invalid() -> None:
    with pytest.raises(UnprocessableError) as caught:
        Grammar("  ").gbnf()

    assert caught.value.code == "constraint_invalid"


# Service: the capability gate.


def test_constrain_given_an_engine_with_grammar_puts_the_gbnf_on_the_request() -> None:
    constrained = constrain(_spec(True), REQUEST, Grammar('root ::= "yes"'))

    assert constrained.grammar == 'root ::= "yes"'
    assert constrained.prompt == REQUEST.prompt


def test_constrain_given_an_engine_without_grammar_raises_not_supported() -> None:
    with pytest.raises(UnprocessableError) as caught:
        constrain(_spec(False), REQUEST, Grammar('root ::= "yes"'))

    assert caught.value.code == "constraint_not_supported"


def test_constrain_given_an_invalid_schema_raises_before_any_engine_check() -> None:
    with pytest.raises(UnprocessableError) as caught:
        constrain(_spec(True), REQUEST, JsonSchema({"type": "null"}))

    assert caught.value.code == "constraint_invalid"


def test_capabilities_llama_cpp_declares_grammar_and_openai_compatible_does_not() -> (
    None
):
    assert llama_cpp_spec().capabilities.supports_grammar is True
    assert openai_compatible.SPEC.capabilities.supports_grammar is False


# Adapter: the grammar reaches llama-server (fake server records each body).


@pytest.fixture
def llama(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[LlamaCppEngine]:
    monkeypatch.setenv("FAKE_LLAMA_BODIES_FILE", str(tmp_path / "bodies.jsonl"))
    model = tmp_path / "tiny.gguf"
    model.write_bytes(b"GGUF")
    engine = LlamaCppEngine(model, 4096, command=[sys.executable, str(FAKE_SERVER)])
    yield engine
    engine.close()


def test_llama_cpp_stream_given_a_grammar_sends_it_and_omits_it_otherwise(
    llama: LlamaCppEngine, tmp_path: Path
) -> None:
    constrained = constrain(llama_cpp_spec(), REQUEST, Grammar('root ::= "a"'))

    list(llama.stream(constrained))
    list(llama.stream(REQUEST))

    lines = (tmp_path / "bodies.jsonl").read_text("utf-8").splitlines()
    first, second = (json.loads(line) for line in lines)
    assert first["grammar"] == 'root ::= "a"'
    assert "grammar" not in second


# Route: POST /api/lab/generate with grammar or jsonSchema (contract P01.15).

URL = "/api/lab/generate"
SCHEMA: dict[str, object] = {"type": "object", "properties": {}}


class RecordingEngine:
    def __init__(self, seen: list[GenerationRequest]) -> None:
        self.seen = seen

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        self.seen.append(request)
        yield TokenEvent("{}")

    def close(self) -> None:
        return


@pytest.fixture
def seen(app: Flask, tmp_path: Path) -> Iterator[list[GenerationRequest]]:
    file = tmp_path / "models" / "org" / "name" / "m.gguf"
    file.parent.mkdir(parents=True)
    file.write_bytes(b"x" * 10)
    app.extensions["lab_data_dir"] = tmp_path
    requests: list[GenerationRequest] = []
    registry = EngineRegistry()
    for name, supports in (("strict", True), ("free", False)):
        spec = _spec(supports)
        registry.register(EngineSpec(name, spec.version, spec.capabilities))
        registry.register_factory(name, lambda m, c: RecordingEngine(requests))
    app.extensions["lab_engines"] = registry
    yield requests
    time.sleep(0.3)  # let the job end before the database goes away


def _generate(
    client: FlaskClient, owner: Login, engine: str = "strict", **body: object
) -> tuple[int, dict[str, object]]:
    payload = {"engine": engine, "modelFile": "org/name/m.gguf", "prompt": "hi"}
    response = client.post(URL, json={**payload, **body}, headers=owner.headers)
    return response.status_code, response.get_json()


def _first(seen: list[GenerationRequest]) -> GenerationRequest:
    deadline = time.monotonic() + 10
    while not seen and time.monotonic() < deadline:
        time.sleep(0.05)
    return seen[0]


def test_generate_given_a_grammar_returns_202_and_the_engine_gets_it(
    client: FlaskClient, login: LoginFactory, seen: list[GenerationRequest]
) -> None:
    status, _ = _generate(client, login(), grammar='root ::= "{}"')

    assert status == 202
    assert _first(seen).grammar == 'root ::= "{}"'


def test_generate_given_a_json_schema_sends_its_gbnf_to_the_engine(
    client: FlaskClient, login: LoginFactory, seen: list[GenerationRequest]
) -> None:
    status, _ = _generate(client, login(), jsonSchema=SCHEMA)

    assert status == 202
    assert _first(seen).grammar == JsonSchema(SCHEMA).gbnf()


def test_generate_given_no_constraint_sends_no_grammar(
    client: FlaskClient, login: LoginFactory, seen: list[GenerationRequest]
) -> None:
    status, _ = _generate(client, login())

    assert status == 202
    assert _first(seen).grammar is None


def test_generate_given_grammar_and_json_schema_returns_422_validation(
    client: FlaskClient, login: LoginFactory, seen: list[GenerationRequest]
) -> None:
    status, body = _generate(client, login(), grammar='root ::= "a"', jsonSchema=SCHEMA)

    assert status == 422
    assert isinstance(body["detail"], list)


def test_generate_given_a_too_long_grammar_returns_422_validation(
    client: FlaskClient, login: LoginFactory, seen: list[GenerationRequest]
) -> None:
    status, body = _generate(client, login(), grammar="a" * 20001)

    assert status == 422
    assert isinstance(body["detail"], list)


@pytest.mark.parametrize(
    ("engine", "body", "code"),
    [
        ("free", {"grammar": 'root ::= "a"'}, "constraint_not_supported"),
        ("free", {"jsonSchema": SCHEMA}, "constraint_not_supported"),
        ("strict", {"grammar": ""}, "constraint_invalid"),
        ("strict", {"jsonSchema": {"type": "null"}}, "constraint_invalid"),
    ],
)
def test_generate_given_a_refused_constraint_returns_422_and_starts_no_job(
    client: FlaskClient,
    login: LoginFactory,
    seen: list[GenerationRequest],
    engine: str,
    body: dict[str, object],
    code: str,
) -> None:
    status, answer = _generate(client, login(), engine, **body)

    assert status == 422
    assert answer["detail"] == {"code": code, "message": ANY}
    time.sleep(0.2)
    assert seen == []
