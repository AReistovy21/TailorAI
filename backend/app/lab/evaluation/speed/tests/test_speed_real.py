"""P3.3 smoke test: a speed run with the real llama-server and a tiny GGUF."""

import os
import time
from pathlib import Path

import pytest

from app.lab.engines.adapters.llama_cpp.engine import LlamaCppEngine
from app.lab.evaluation.speed.runner import run_speed

_DIR = os.environ.get("LLAMA_CPP_DIR", "")
_SERVER = next(
    (
        Path(_DIR, name)
        for name in ("llama-server.exe", "llama-server")
        if _DIR and Path(_DIR, name).is_file()
    ),
    None,
)
_GGUF = os.environ.get("LLAMA_TEST_GGUF", "")


@pytest.mark.skipif(
    _SERVER is None or not Path(_GGUF).is_file(),
    reason="needs LLAMA_CPP_DIR with llama-server and LLAMA_TEST_GGUF (a tiny GGUF)",
)
def test_run_speed_with_real_llama_server_gives_positive_ttft_and_tpot() -> None:
    engine = LlamaCppEngine(Path(_GGUF), 512, command=[str(_SERVER)])
    try:
        assert engine.max_concurrency >= 1
        report = run_speed(
            engine,
            ["The capital of France is", "One, two, three,", "Water boils at"],
            max_tokens=8,
            clock=time.perf_counter,
        )
    finally:
        engine.close()
    assert report.requests == 3
    assert report.ttft.p50 > 0
    assert report.tpot is not None and report.tpot.p50 > 0
