"""P3.3: the llama.cpp adapter declares the parallel slots llama-server runs."""

import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.lab.engines.adapters.llama_cpp.engine import LlamaCppEngine
from app.lab.engines.contract import GenerationRequest

FAKE = Path(__file__).with_name("fake_llama_server.py")
COMMAND = [sys.executable, str(FAKE)]


@pytest.fixture
def model(tmp_path: Path) -> Path:
    path = tmp_path / "tiny.gguf"
    path.write_bytes(b"GGUF")
    return path


@pytest.fixture
def engines() -> Iterator[list[LlamaCppEngine]]:
    started: list[LlamaCppEngine] = []
    yield started
    for engine in started:
        engine.close()


def _start(engines: list[LlamaCppEngine], model: Path) -> LlamaCppEngine:
    engine = LlamaCppEngine(model, 4096, command=COMMAND)
    engines.append(engine)
    return engine


def test_max_concurrency_given_props_is_the_server_slot_count(
    engines: list[LlamaCppEngine], model: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_LLAMA_SLOTS", "3")
    assert _start(engines, model).max_concurrency == 3


def test_max_concurrency_given_a_build_without_props_is_one(
    engines: list[LlamaCppEngine], model: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("FAKE_LLAMA_SLOTS", raising=False)
    assert _start(engines, model).max_concurrency == 1


def test_parallel_streams_on_one_engine_all_complete(
    engines: list[LlamaCppEngine], model: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_LLAMA_SLOTS", "2")
    engine = _start(engines, model)
    texts: list[str] = []

    def run() -> None:
        events = engine.stream(GenerationRequest("Say", max_tokens=8))
        texts.append("".join(event.text for event in events))

    threads = [threading.Thread(target=run) for _ in range(engine.max_concurrency)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)
    assert texts == ["Hello", "Hello"]
