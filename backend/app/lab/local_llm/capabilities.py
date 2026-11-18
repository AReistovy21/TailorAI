"""Capabilities the llama.cpp engine plugin declares to the engine registry."""

from collections.abc import MutableMapping
from dataclasses import dataclass

ENGINE_NAME = "llama.cpp"


@dataclass(frozen=True)
class EngineCapabilities:
    gguf_formats: frozenset[str]
    kv_cache_types: frozenset[str]
    max_token_probabilities: int


# shortcut: static prototype values; the periodic detection job (F10) should probe them.
LLAMA_CPP_CAPABILITIES = EngineCapabilities(
    gguf_formats=frozenset(
        {
            "F32",
            "F16",
            "BF16",
            "Q8_0",
            "Q6_K",
            "Q5_K_M",
            "Q5_K_S",
            "Q4_K_M",
            "Q4_K_S",
            "Q4_0",
            "Q3_K_M",
            "Q2_K",
            "IQ4_XS",
        }
    ),
    kv_cache_types=frozenset(
        {"f32", "f16", "bf16", "q8_0", "q5_1", "q5_0", "q4_1", "q4_0", "iq4_nl"}
    ),
    max_token_probabilities=20,
)


def declare_capabilities(
    registry: MutableMapping[tuple[str, str], object], version: str
) -> EngineCapabilities:
    """Register the llama.cpp capabilities for one runtime version (in-process)."""
    registry[(ENGINE_NAME, version)] = LLAMA_CPP_CAPABILITIES
    return LLAMA_CPP_CAPABILITIES
