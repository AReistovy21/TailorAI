"""P1.20: vLLM adapter, tested against a fake `vllm serve` subprocess."""

import json
import os
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.lab.engines.adapters import vllm as adapter
from app.lab.engines.adapters.vllm.engine import VLLMEngine, VLLMError
from app.lab.engines.contract import GenerationRequest, TokenEvent, TokenLogprob
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.registry import EngineRegistry

FAKE = Path(__file__).with_name("fake_vllm_server.py")
COMMAND = [sys.executable, str(FAKE)]


def _alive(pid: int) -> bool:
    if sys.platform == "win32":  # os.kill(pid, 0) would terminate the process here
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        return str(pid) in out.split()
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def _assert_pids_gone(pids_file: Path, *, server_only: bool = False) -> None:
    pids: list[int] = json.loads(pids_file.read_text(encoding="utf-8"))
    assert len(pids) == 2
    if server_only:
        pids = pids[:1]
    deadline = time.monotonic() + 5
    while any(_alive(pid) for pid in pids) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert [pid for pid in pids if _alive(pid)] == []


@pytest.fixture
def pids_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "pids.json"
    monkeypatch.setenv("FAKE_VLLM_PIDS_FILE", str(path))
    return path


@pytest.fixture
def model(tmp_path: Path) -> Path:
    path = tmp_path / "tiny-awq"
    path.mkdir()
    return path


@pytest.fixture
def started() -> Iterator[list[VLLMEngine]]:
    engines: list[VLLMEngine] = []
    yield engines
    for engine in engines:
        engine.close()


def _engine(started: list[VLLMEngine], model: Path) -> VLLMEngine:
    engine = VLLMEngine(model, 4096, command=COMMAND)
    started.append(engine)
    return engine


def test_stream_yields_tokens_with_top_logprobs(
    started: list[VLLMEngine], model: Path
) -> None:
    engine = _engine(started, model)

    events = list(engine.stream(GenerationRequest("Say", max_tokens=8, top_logprobs=2)))

    assert events == [
        TokenEvent("Hel", (TokenLogprob("Hel", -0.1), TokenLogprob("He", -2.5))),
        TokenEvent("lo", (TokenLogprob("lo", -0.2),)),
    ]


def test_start_runs_vllm_serve_on_loopback_with_the_context(
    started: list[VLLMEngine],
    model: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    argv_file = tmp_path / "argv.json"
    monkeypatch.setenv("FAKE_VLLM_ARGV_FILE", str(argv_file))

    _engine(started, model)

    argv = json.loads(argv_file.read_text(encoding="utf-8"))
    assert argv[:2] == ["serve", str(model)]
    assert argv[argv.index("--host") + 1] == "127.0.0.1"
    assert argv[argv.index("--max-model-len") + 1] == "4096"


def test_start_given_a_missing_model_raises_without_the_absolute_path(
    tmp_path: Path,
) -> None:
    with pytest.raises(VLLMError) as caught:
        VLLMEngine(tmp_path / "nope", 4096, command=COMMAND)

    assert str(tmp_path) not in str(caught.value)


def test_start_given_a_server_that_exits_raises_with_the_exit_code(
    model: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_VLLM_EXIT_EARLY", "1")

    with pytest.raises(VLLMError, match="3"):
        VLLMEngine(model, 4096, command=COMMAND, startup_timeout_s=10)


def test_start_given_a_server_that_never_gets_healthy_times_out(model: Path) -> None:
    silent = [sys.executable, "-c", "import time; time.sleep(60)"]

    with pytest.raises(VLLMError):
        VLLMEngine(model, 4096, command=silent, startup_timeout_s=1)


def test_close_is_idempotent_and_blocks_further_streams(
    started: list[VLLMEngine], model: Path
) -> None:
    engine = _engine(started, model)

    engine.close()
    engine.close()

    with pytest.raises(VLLMError):
        list(engine.stream(GenerationRequest("Say", max_tokens=1)))


def test_close_stops_the_server_and_its_child(model: Path, pids_file: Path) -> None:
    engine = VLLMEngine(model, 4096, command=COMMAND)

    engine.close()

    _assert_pids_gone(pids_file)


def test_startup_timeout_leaves_no_process(
    model: Path, pids_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_VLLM_HANG", "1")

    with pytest.raises(VLLMError):
        VLLMEngine(model, 4096, command=COMMAND, startup_timeout_s=2)

    _assert_pids_gone(pids_file)


def test_early_exit_leaves_no_process(
    model: Path, pids_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_VLLM_EXIT_EARLY", "1")

    with pytest.raises(VLLMError):
        VLLMEngine(model, 4096, command=COMMAND, startup_timeout_s=10)

    # Windows has no process group: taskkill /T cannot find the child of a dead parent.
    _assert_pids_gone(pids_file, server_only=sys.platform == "win32")


def test_each_engine_gets_its_own_port(started: list[VLLMEngine], model: Path) -> None:
    first, second = _engine(started, model), _engine(started, model)

    assert list(first.stream(GenerationRequest("a", max_tokens=1)))
    assert list(second.stream(GenerationRequest("b", max_tokens=1)))


def test_register_lists_awq_gptq_fp8_with_their_gpu_architecture() -> None:
    registry = EngineRegistry()

    adapter.register(registry)

    (spec,) = registry.specs()
    caps = spec.capabilities
    assert spec.name == "vllm"
    assert caps.weight_formats == frozenset({"awq", "gptq", "fp8"})
    assert caps.min_gpu_arch["fp8"] == (8, 9)
    assert caps.max_token_probabilities >= 1


def test_register_without_the_binary_lists_but_does_not_install(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(adapter, "find_binary", lambda: None)
    registry = EngineRegistry()
    adapter.register(registry)

    assert not registry.is_installed("vllm")
    with pytest.raises(EngineNotInstalledError):
        registry.create("vllm", "any", 4096)


def test_register_with_a_binary_installs_a_factory(
    monkeypatch: pytest.MonkeyPatch, model: Path
) -> None:
    monkeypatch.setattr(adapter, "find_binary", lambda: COMMAND)
    registry = EngineRegistry()
    adapter.register(registry)

    engine = registry.create("vllm", str(model), 4096)
    try:
        assert list(engine.stream(GenerationRequest("Say", max_tokens=1)))
    finally:
        engine.close()


@pytest.mark.skipif(
    not (os.environ.get("VLLM_PATH") and os.environ.get("VLLM_TEST_MODEL")),
    reason="needs vllm, a CUDA GPU, VLLM_PATH and VLLM_TEST_MODEL",
)
def test_real_vllm_streams_a_token() -> None:
    command = adapter.find_binary()
    assert command is not None
    engine = VLLMEngine(os.environ["VLLM_TEST_MODEL"], 512, command=command)
    try:
        assert list(engine.stream(GenerationRequest("Hello", max_tokens=2)))
    finally:
        engine.close()
