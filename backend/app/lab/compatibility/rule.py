"""Enabled option = engine capabilities, GPU architecture and weight format."""

import re
from dataclasses import dataclass

from app.lab.engines.capabilities import EngineCapabilities

_GGUF_LABEL = re.compile(
    r"(?:^|[-.])(I?Q\d+(?:_[A-Z0-9]+)*|BF16|F16|F32)(?=$|[-.])", re.IGNORECASE
)


@dataclass(frozen=True)
class Compatibility:
    enabled: bool
    blocked_reason: str | None


def weight_format_of(file_name: str) -> str | None:
    lower = file_name.lower()
    if lower.endswith(".safetensors"):
        return "safetensors"
    if not lower.endswith(".gguf"):
        return None
    labels = _GGUF_LABEL.findall(file_name[: -len(".gguf")])
    return labels[-1].upper() if labels else None


def check_compatibility(
    caps: EngineCapabilities,
    weight_format: str | None,
    gpu_arch: tuple[int, int] | None,
) -> Compatibility:
    if weight_format is None:
        return Compatibility(True, None)
    if weight_format not in caps.weight_formats:
        reason = f"The engine does not support the {weight_format} format."
        return Compatibility(False, reason)
    minimum = caps.min_gpu_arch.get(weight_format)
    if minimum and gpu_arch and gpu_arch < minimum:
        reason = (
            f"{weight_format} needs CUDA compute capability "
            f"{minimum[0]}.{minimum[1]} or higher, "
            f"this GPU has {gpu_arch[0]}.{gpu_arch[1]}."
        )
        return Compatibility(False, reason)
    return Compatibility(True, None)
