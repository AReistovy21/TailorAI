"""llama.cpp: declaration only until P1.13 adds the adapter and its factory."""

from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.registry import EngineRegistry
from app.lab.local_llm.capabilities import ENGINE_NAME, LLAMA_CPP_CAPABILITIES

# shortcut: static version label; the detection job (P1.10/P1.11) reads the real one.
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
        ),
    )


def register(registry: EngineRegistry) -> None:
    registry.register(llama_cpp_spec())
