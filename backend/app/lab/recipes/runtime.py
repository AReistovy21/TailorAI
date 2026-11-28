"""Runtime options of an inference profile; not part of the recipe hash."""

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel
from app.lab.engines.capabilities import EngineCapabilities
from app.lab.recipes.validity import RecipeValidity


class RuntimeOptions(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(frozen=True, extra="forbid")

    kv_cache_type: str | None = Field(default=None, min_length=1, max_length=50)
    cuda_graphs: bool = False


def check_engine_options(
    options: RuntimeOptions, caps: EngineCapabilities
) -> RecipeValidity:
    """Valid only inside the engine capability snapshot (no GPU: a profile has none)."""
    reasons: list[str] = []
    kv = options.kv_cache_type
    if kv is not None and kv not in caps.kv_cache_types:
        reasons.append(f"The engine does not support the {kv} KV cache type.")
    if options.cuda_graphs and not caps.cuda_graphs:
        reasons.append("The engine does not support CUDA graphs.")
    return RecipeValidity(not reasons, tuple(reasons))


def check_runtime_options(
    options: RuntimeOptions,
    caps: EngineCapabilities,
    gpu_arch: tuple[int, int] | None,
) -> RecipeValidity:
    """The engine check, plus the local GPU for CUDA graphs."""
    result = check_engine_options(options, caps)
    if not result.valid or not options.cuda_graphs or gpu_arch is not None:
        return result
    return RecipeValidity(False, ("CUDA graphs need an NVIDIA GPU.",))
