"""A recipe is valid only inside engine capabilities, GPU, plugin and goal."""

from dataclasses import dataclass

from app.lab.compatibility.rule import check_compatibility
from app.lab.engines.capabilities import EngineCapabilities
from app.lab.quantization.contract import Estimate, PluginMetadata
from app.lab.recipes.schema import Recipe


@dataclass(frozen=True)
class Goal:
    max_size_bytes: int | None = None


@dataclass(frozen=True)
class RecipeValidity:
    valid: bool
    reasons: tuple[str, ...]


def plugin_gpu_reason(
    meta: PluginMetadata, gpu_arch: tuple[int, int] | None
) -> str | None:
    """Why a CUDA plugin cannot run without a GPU; None when it can."""
    if meta.hardware == "cuda" and gpu_arch is None:
        return f"The {meta.method} plugin needs an NVIDIA GPU."
    return None


def check_recipe(
    recipe: Recipe,
    caps: EngineCapabilities,
    meta: PluginMetadata,
    gpu_arch: tuple[int, int] | None,
    estimate: Estimate,
    goal: Goal,
) -> RecipeValidity:
    reasons: list[str] = []
    compat = check_compatibility(caps, recipe.format, gpu_arch)
    if compat.blocked_reason:
        reasons.append(compat.blocked_reason)
    gpu_reason = plugin_gpu_reason(meta, gpu_arch)
    if gpu_reason:
        reasons.append(gpu_reason)
    if recipe.format not in meta.formats:
        reasons.append(
            f"The plugin for {recipe.method} does not produce the "
            f"{recipe.format} format."
        )
    if meta.calibration == "required" and not recipe.calibration_dataset:
        reasons.append(f"{recipe.method} needs a calibration dataset.")
    if goal.max_size_bytes is not None and estimate.size_bytes > goal.max_size_bytes:
        reasons.append(
            f"Estimated size {estimate.size_bytes} bytes is above the goal "
            f"of {goal.max_size_bytes} bytes."
        )
    return RecipeValidity(not reasons, tuple(reasons))
