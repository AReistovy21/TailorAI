"""The registry the app starts with: every adapter found in `engines/adapters`."""

from app.lab.engines import adapters
from app.lab.engines.discovery import discover_adapters
from app.lab.engines.registry import EngineRegistry


def build_registry() -> EngineRegistry:
    registry = EngineRegistry()
    discover_adapters(registry, adapters)
    return registry
