"""What an inference engine declares it can do, as immutable data."""

from collections.abc import Mapping
from dataclasses import dataclass

DEFAULT_MEMORY_OVERHEAD_BYTES = 1024**3


@dataclass(frozen=True)
class EngineCapabilities:
    """Declaration of one engine version; never read from a live engine."""

    weight_formats: frozenset[str]
    kv_cache_types: frozenset[str]
    # CUDA compute capability (major, minor) a weight format needs; absent = any GPU.
    min_gpu_arch: Mapping[str, tuple[int, int]]
    max_token_probabilities: int
    supports_tool_calls: bool
    memory_overhead_bytes: int = DEFAULT_MEMORY_OVERHEAD_BYTES
    # The engine serves the model of its running session: a request may omit it.
    serves_own_model: bool = False
    # The engine can run with CUDA graphs (P2.10); needs an NVIDIA GPU.
    cuda_graphs: bool = False
    # The engine follows a GBNF grammar while decoding (P7.1).
    supports_grammar: bool = False

    def __post_init__(self) -> None:
        if not self.weight_formats:
            raise ValueError("an engine must declare at least one weight format")
        if self.memory_overhead_bytes < 0:
            raise ValueError("memory_overhead_bytes cannot be negative")
        if self.max_token_probabilities < 0:
            raise ValueError("max_token_probabilities cannot be negative")
        unknown = set(self.min_gpu_arch) - self.weight_formats
        if unknown:
            raise ValueError(
                f"min_gpu_arch names undeclared formats: {sorted(unknown)}"
            )


@dataclass(frozen=True)
class EngineSpec:
    name: str
    version: str
    capabilities: EngineCapabilities
