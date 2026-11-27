"""API shape of the engine list."""

from typing import Self

from app.core.schemas import ApiModel
from app.lab.engines.capabilities import EngineSpec


class EngineRead(ApiModel):
    name: str
    version: str
    installed: bool
    memory_overhead_bytes: int
    weight_formats: list[str]
    kv_cache_types: list[str]
    min_gpu_arch: dict[str, str]
    max_token_probabilities: int
    supports_tool_calls: bool
    cuda_graphs: bool

    @classmethod
    def from_domain(cls, spec: EngineSpec, *, installed: bool) -> Self:
        caps = spec.capabilities
        return cls(
            name=spec.name,
            version=spec.version,
            installed=installed,
            memory_overhead_bytes=caps.memory_overhead_bytes,
            weight_formats=sorted(caps.weight_formats),
            kv_cache_types=sorted(caps.kv_cache_types),
            min_gpu_arch={f: f"{a}.{b}" for f, (a, b) in caps.min_gpu_arch.items()},
            max_token_probabilities=caps.max_token_probabilities,
            supports_tool_calls=caps.supports_tool_calls,
            cuda_graphs=caps.cuda_graphs,
        )


class EngineList(ApiModel):
    items: list[EngineRead]
    total: int
