"""Compatibility of one weight file with one engine."""

from app.core.errors import NotFoundError
from app.lab.compatibility.rule import (
    Compatibility,
    check_compatibility,
    weight_format_of,
)
from app.lab.engines.registry import EngineRegistry


def check_file(
    registry: EngineRegistry,
    engine: str,
    weight_file: str,
    gpu_arch: tuple[int, int] | None,
) -> tuple[str | None, Compatibility]:
    specs = [spec for spec in registry.specs() if spec.name == engine]
    if not specs:
        raise NotFoundError("engine_not_found", f"Unknown engine {engine}.")
    weight_format = weight_format_of(weight_file)
    # specs() is sorted by version, so the last one is the newest.
    return weight_format, check_compatibility(
        specs[-1].capabilities, weight_format, gpu_arch
    )
