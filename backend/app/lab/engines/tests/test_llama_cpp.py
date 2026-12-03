"""P1.13: llama.cpp adapter, tested against a fake llama-server subprocess."""

import json
import os
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.lab.engines.adapters import llama_cpp
from app.lab.engines.adapters.llama_cpp.engine import LlamaCppEngine, LlamaCppError
from app.lab.engines.contract import GenerationRequest, TokenEvent, TokenLogprob
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.registry import EngineRegistry
from app.lab.engines.tests.pids import assert_pids_gone

FAKE = Path(__file__).with_name("fake_llama_server.py")
COMMAND = [sys.executable, str(FAKE)]
ENV = "LLAMA_SERVER_PATH"


@pytest.fixture
def model(tmp_path: Path) -> Path:
    path = tmp_path / "tiny.gguf"
    path.write_bytes(b"GGUF")
    return path


@pytest.fixture
def pids_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "pids.json"
    monkeypatch.setenv("FAKE_LLAMA_PIDS_FILE", str(path))
    return path


@pytest.fixture
def started(model: Path) -> Iterator[list[LlamaCppEngine]]:
    engines: list[LlamaCppEngine] = []
    yield engines
    for engine in engines:
        engine.close()


def _engine(
    started: list[LlamaCppEngine], model: Path, **kwargs: object
) -> LlamaCppEngine:
    engine = LlamaCppEngine(model, 4096, command=COMMAND, **kwargs)  # type: ignore[arg-type]  # test helper
    started.append(engine)
    return engine


def test_stream_given_a_running_server_yields_tokens_with_top_logprobs(
    started: list[LlamaCppEngine], model: Path
) -> None:
    engine = _engine(started, model)

    events = list(engine.stream(GenerationRequest("Say", max_tokens=8, top_logprobs=2)))

    assert events == [
        TokenEvent("Hel", (TokenLogprob("Hel", -0.1), TokenLogprob("He", -2.5))),
        TokenEvent("lo", (TokenLogprob("lo", -0.2),)),
    ]


def test_stream_given_no_logprobs_requested_returns_plain_tokens(
    started: list[LlamaCppEngine], model: Path
) -> None:
    engine = _engine(started, model)

    events = list(engine.stream(GenerationRequest("Say", max_tokens=8)))

    assert events == [TokenEvent("Hel"), TokenEvent("lo")]


def test_stream_given_max_tokens_stops_after_that_many(
    started: list[LlamaCppEngine], model: Path
) -> None:
    engine = _engine(started, model)

    events = list(engine.stream(GenerationRequest("Say", max_tokens=1)))

    assert [e.text for e in events] == ["Hel"]


def test_stream_given_closed_iterator_cancels_and_a_new_stream_works(
    started: list[LlamaCppEngine], model: Path
) -> None:
    engine = _engine(started, model)
    first = engine.stream(GenerationRequest("Say", max_tokens=8))
    assert next(first).text == "Hel"
    first.close()

    assert [e.text for e in engine.stream(GenerationRequest("Say", max_tokens=8))] == [
        "Hel",
        "lo",
    ]


def test_start_passes_an_argument_list_with_model_context_and_a_loopback_port(
    started: list[LlamaCppEngine],
    model: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    argv_file = tmp_path / "argv.json"
    monkeypatch.setenv("FAKE_LLAMA_ARGV_FILE", str(argv_file))

    _engine(started, model)

    argv = json.loads(argv_file.read_text(encoding="utf-8"))
    assert argv[argv.index("--model") + 1] == str(model)
    assert argv[argv.index("--ctx-size") + 1] == "4096"
    assert argv[argv.index("--host") + 1] == "127.0.0.1"
    assert int(argv[argv.index("--port") + 1]) > 0


def test_start_given_a_model_path_that_looks_like_shell_code_runs_no_shell(
    started: list[LlamaCppEngine], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marker = Path("pwned")  # a shell would run `touch pwned` in the working directory
    evil = tmp_path / "x; touch pwned && echo.gguf"
    evil.write_bytes(b"GGUF")

    _engine(started, evil)

    assert not marker.exists()


def test_server_output_lines_go_to_the_log_callback(
    started: list[LlamaCppEngine], model: Path
) -> None:
    lines: list[str] = []

    _engine(started, model, log=lines.append)

    deadline = time.monotonic() + 5
    while "fake-llama ready" not in lines and time.monotonic() < deadline:
        time.sleep(0.05)
    assert "fake-llama ready" in lines


def test_start_given_missing_model_file_raises_before_spawning(tmp_path: Path) -> None:
    with pytest.raises(LlamaCppError) as caught:
        LlamaCppEngine(tmp_path / "missing.gguf", 4096, command=COMMAND)

    assert str(tmp_path) not in str(caught.value)  # no absolute host path leaks


def test_start_given_server_that_exits_early_raises_with_its_exit_code(
    model: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_LLAMA_EXIT_EARLY", "1")

    with pytest.raises(LlamaCppError, match="3"):
        LlamaCppEngine(model, 4096, command=COMMAND, startup_timeout_s=10)


def test_start_given_server_that_never_gets_healthy_times_out_and_kills_it(
    model: Path,
) -> None:
    sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]

    with pytest.raises(LlamaCppError):
        LlamaCppEngine(model, 4096, command=sleeper, startup_timeout_s=1)


def test_close_stops_the_process_and_is_idempotent(
    started: list[LlamaCppEngine], model: Path
) -> None:
    engine = _engine(started, model)

    engine.close()
    engine.close()

    with pytest.raises(LlamaCppError):
        list(engine.stream(GenerationRequest("Say", max_tokens=1)))


def test_close_stops_the_server_and_its_child(model: Path, pids_file: Path) -> None:
    engine = LlamaCppEngine(model, 4096, command=COMMAND)

    engine.close()

    assert_pids_gone(pids_file)


def test_startup_timeout_leaves_no_process(
    model: Path, pids_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_LLAMA_HANG", "1")

    with pytest.raises(LlamaCppError):
        LlamaCppEngine(model, 4096, command=COMMAND, startup_timeout_s=2)

    assert_pids_gone(pids_file)


def test_early_exit_leaves_no_process(
    model: Path, pids_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_LLAMA_EXIT_EARLY", "1")

    with pytest.raises(LlamaCppError):
        LlamaCppEngine(model, 4096, command=COMMAND, startup_timeout_s=10)

    assert_pids_gone(pids_file)


def test_register_given_binary_in_env_installs_a_factory(
    model: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        ENV, str(model)
    )  # any existing file: only its presence is checked
    registry = EngineRegistry()

    llama_cpp.register(registry)

    assert registry.is_installed("llama.cpp")


@pytest.mark.parametrize("value", [None, "/does/not/exist/llama-server"])
def test_register_given_no_binary_declares_the_engine_without_a_factory(
    value: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    if value is None:
        monkeypatch.delenv(ENV, raising=False)
    else:
        monkeypatch.setenv(ENV, value)
    registry = EngineRegistry()

    llama_cpp.register(registry)

    assert [spec.name for spec in registry.specs()] == ["llama.cpp"]
    with pytest.raises(EngineNotInstalledError):
        registry.create("llama.cpp", "m.gguf", 4096)


@pytest.mark.skipif(
    not (os.environ.get(ENV) and os.environ.get("LLAMA_TEST_GGUF")),
    reason="needs LLAMA_SERVER_PATH and LLAMA_TEST_GGUF (a tiny GGUF)",
)
def test_real_llama_server_streams_at_least_one_token() -> None:
    engine = LlamaCppEngine(
        Path(os.environ["LLAMA_TEST_GGUF"]), 512, command=[os.environ[ENV]]
    )
    try:
        events = list(engine.stream(GenerationRequest("Hello", max_tokens=4)))
    finally:
        engine.close()

    assert events


# P1.26 F4: a chat request goes through the model's own chat template.


@pytest.fixture
def prompts_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "prompts.jsonl"
    monkeypatch.setenv("FAKE_LLAMA_PROMPTS_FILE", str(path))
    return path


def _prompts(path: Path) -> list[str]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines()]


def test_stream_given_chat_sends_the_templated_prompt(
    started: list[LlamaCppEngine], model: Path, prompts_file: Path
) -> None:
    engine = _engine(started, model)

    events = list(engine.stream(GenerationRequest("Capital?", 8, chat=True)))

    assert [e.text for e in events] == ["Hel", "lo"]
    assert _prompts(prompts_file) == ["<|user|>Capital?<|assistant|>"]


def test_stream_given_raw_sends_the_prompt_as_is(
    started: list[LlamaCppEngine], model: Path, prompts_file: Path
) -> None:
    engine = _engine(started, model)

    list(engine.stream(GenerationRequest("Capital?", 8)))

    assert _prompts(prompts_file) == ["Capital?"]


def test_stream_given_chat_on_a_server_without_template_endpoint_sends_raw(
    started: list[LlamaCppEngine],
    model: Path,
    prompts_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FAKE_LLAMA_NO_TEMPLATE", "1")
    engine = _engine(started, model)

    list(engine.stream(GenerationRequest("Capital?", 8, chat=True)))

    assert _prompts(prompts_file) == ["Capital?"]


# P3.5b-1: temperature and system prompt.


@pytest.fixture
def bodies_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "bodies.jsonl"
    monkeypatch.setenv("FAKE_LLAMA_BODIES_FILE", str(path))
    return path


def _bodies(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines()]


def test_stream_given_a_temperature_sends_it_in_the_body(
    started: list[LlamaCppEngine], model: Path, bodies_file: Path
) -> None:
    engine = _engine(started, model)

    list(engine.stream(GenerationRequest("Capital?", 8, temperature=0.0)))

    assert _bodies(bodies_file)[0]["temperature"] == 0.0


def test_stream_without_a_temperature_sends_none(
    started: list[LlamaCppEngine], model: Path, bodies_file: Path
) -> None:
    engine = _engine(started, model)

    list(engine.stream(GenerationRequest("Capital?", 8)))

    assert "temperature" not in _bodies(bodies_file)[0]


def test_stream_given_a_system_prompt_templates_it_before_the_user_turn(
    started: list[LlamaCppEngine], model: Path, prompts_file: Path
) -> None:
    engine = _engine(started, model)

    request = GenerationRequest("Capital?", 8, chat=True, system_prompt="Judge.")
    list(engine.stream(request))

    assert _prompts(prompts_file) == [
        "<|system|>Judge.<|user|>Capital?<|assistant|>"
    ]


def test_stream_given_a_system_prompt_and_no_template_raises_without_raw_fallback(
    started: list[LlamaCppEngine],
    model: Path,
    prompts_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FAKE_LLAMA_NO_TEMPLATE", "1")
    engine = _engine(started, model)

    request = GenerationRequest("Capital?", 8, chat=True, system_prompt="Judge.")
    with pytest.raises(LlamaCppError):
        list(engine.stream(request))

    assert not prompts_file.exists()


def test_llama_cpp_spec_declares_cuda_graphs() -> None:
    assert llama_cpp.llama_cpp_spec().capabilities.cuda_graphs is True
