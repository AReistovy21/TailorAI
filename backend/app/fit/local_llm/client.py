"""Adapter for the local llama.cpp runtime that runs Gemma-2-2B-IT GGUF air-gapped."""

import importlib
import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from app.core.errors import DomainError

# Small context keeps the default 2B Q4_K_M model near 1.6 GB of RAM.
N_CTX = 2048
MICRO_BENCHMARK_TOKENS = 128


class LocalModelUnavailableError(DomainError):
    status = 503


@dataclass(frozen=True)
class MicroBenchmark:
    """Result of a short real inference: time to first token and decode speed."""

    tokens: int
    ttft_s: float
    tokens_per_s: float


class LocalLlm(Protocol):
    """Local inference used by the Semantic Profiler and the Sandbox Worker."""

    def generate(
        self,
        prompt: str,
        *,
        max_tokens: int,
        grammar: str | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str: ...

    def micro_benchmark(self, prompt: str) -> MicroBenchmark: ...


class LlamaCppClient:
    """LocalLlm backed by llama-cpp-python; loads the GGUF file from disk only."""

    def __init__(
        self,
        model_path: str,
        *,
        runtime: Any = None,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._model_path = model_path
        self._runtime = runtime
        self._clock = clock
        self._llama: Any = None

    def generate(
        self,
        prompt: str,
        *,
        max_tokens: int,
        grammar: str | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        """Complete the prompt, optionally constrained by GBNF or JSON Schema."""
        if grammar is not None and json_schema is not None:
            raise ValueError("Pass either grammar or json_schema, not both")
        llama = self._load()
        result = llama.create_completion(
            prompt, max_tokens=max_tokens, grammar=self._grammar(grammar, json_schema)
        )
        return str(result["choices"][0]["text"])

    def micro_benchmark(self, prompt: str) -> MicroBenchmark:
        """Stream a short real completion and measure TTFT and throughput."""
        llama = self._load()
        start = self._clock()
        first = last = start
        tokens = 0
        for _ in llama.create_completion(
            prompt, max_tokens=MICRO_BENCHMARK_TOKENS, stream=True
        ):
            last = self._clock()
            if tokens == 0:
                first = last
            tokens += 1
        decode_s = last - first
        return MicroBenchmark(
            tokens=tokens,
            ttft_s=first - start,
            tokens_per_s=(tokens - 1) / decode_s if decode_s > 0 else 0.0,
        )

    def _grammar(self, gbnf: str | None, schema: dict[str, Any] | None) -> Any:
        grammar_type = self._llama_cpp().LlamaGrammar
        if gbnf is not None:
            return grammar_type.from_string(gbnf)
        if schema is not None:
            return grammar_type.from_json_schema(json.dumps(schema))
        return None

    def _load(self) -> Any:
        if self._llama is not None:
            return self._llama
        path = Path(self._model_path)
        if not path.is_file() or not os.access(path, os.R_OK):
            raise self._unavailable("is missing or unreadable")
        try:
            self._llama = self._llama_cpp().Llama(
                model_path=str(path),
                n_ctx=N_CTX,
                n_gpu_layers=-1,  # uses a local GPU when the build has one, else CPU
                use_mmap=True,
                verbose=False,
            )
        except ValueError as error:
            raise self._unavailable("could not be loaded by llama.cpp") from error
        return self._llama

    def _llama_cpp(self) -> Any:
        if self._runtime is None:
            # Lazy import: the native runtime is only needed where inference runs.
            self._runtime = importlib.import_module("llama_cpp")
        return self._runtime

    def _unavailable(self, reason: str) -> LocalModelUnavailableError:
        # Only the file name: the message must not leak absolute host paths.
        name = Path(self._model_path).name
        return LocalModelUnavailableError(
            "local_model_unavailable",
            f"Local model file '{name}' {reason}; check FIT_LOCAL_MODEL_PATH.",
        )
