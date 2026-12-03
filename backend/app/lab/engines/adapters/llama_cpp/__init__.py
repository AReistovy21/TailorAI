"""llama.cpp: declares the engine and, when `llama-server` is installed, its factory.

The binary is the file named by env `LLAMA_SERVER_PATH`; without it the engine is
listed but not installed.
"""

import os
from pathlib import Path

from app.lab.engines.adapters.llama_cpp.engine import LlamaCppEngine
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import InferenceEngine
from app.lab.engines.registry import EngineRegistry
from app.lab.local_llm.capabilities import ENGINE_NAME, LLAMA_CPP_CAPABILITIES

BINARY_ENV = "LLAMA_SERVER_PATH"
# shortcut: static version label, the binary is not asked for its version;
# the detection job (P1.10/P1.11) reads the real one.
LLAMA_CPP_VERSION = "unversioned"


def llama_cpp_spec() -> EngineSpec:
    declared = LLAMA_CPP_CAPABILITIES
    return EngineSpec(
        name=ENGINE_NAME,
        version=LLAMA_CPP_VERSION,
        capabilities=EngineCapabilities(
            weight_formats=declared.gguf_formats,
            kv_cache_types=declared.kv_cache_types,
            min_gpu_arch={},
            max_token_probabilities=declared.max_token_probabilities,
            supports_tool_calls=False,
            # shortcut: static like the other fields (CUDA builds use graphs by
            # default); the detection job should probe it per build.
            cuda_graphs=True,
            supports_grammar=True,
        ),
    )


def register(registry: EngineRegistry) -> None:
    registry.register(llama_cpp_spec())
    binary = os.environ.get(BINARY_ENV)
    if not binary or not Path(binary).is_file():
        return

    def factory(model: str, context: int) -> InferenceEngine:
        return LlamaCppEngine(model, context, command=[binary])

    registry.register_factory(ENGINE_NAME, factory)
