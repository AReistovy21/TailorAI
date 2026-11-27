"""Runtime options of an inference profile; not part of the recipe hash."""

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel
from app.lab.engines.capabilities import EngineCapabilities
from app.lab.recipes.validity import RecipeValidity


class RuntimeOptions(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(frozen=True, extra="forbid")

    kv_cache_type: str | None = Field(default=None, min_length=1, max_length=50)
    cuda_graphs: bool = False


def check_runtime_options(
    options: RuntimeOptions,
    caps: EngineCapabilities,
    gpu_arch: tuple[int, int] | None,
) -> RecipeValidity:
    """Valid only inside the engine capability snapshot and the local GPU."""
    reasons: list[str] = []
    kv = options.kv_cache_type
    if kv is not None and kv not in caps.kv_cache_types:
        reasons.append(f"The engine does not support the {kv} KV cache type.")
    if options.cuda_graphs and not caps.cuda_graphs:
        reasons.append("The engine does not support CUDA graphs.")
    elif options.cuda_graphs and gpu_arch is None:
        reasons.append("CUDA graphs need an NVIDIA GPU.")
    return RecipeValidity(not reasons, tuple(reasons))
