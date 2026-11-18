"""Engines the machine knows: declarations plus the adapters that can run them."""

from app.core.errors import NotFoundError
from app.lab.engines.capabilities import EngineSpec
from app.lab.engines.contract import EngineFactory, InferenceEngine
from app.lab.engines.errors import EngineNotInstalledError


class EngineRegistry:
    def __init__(self) -> None:
        self._specs: dict[tuple[str, str], EngineSpec] = {}
        self._factories: dict[str, EngineFactory] = {}

    def register(self, spec: EngineSpec) -> None:
        key = (spec.name, spec.version)
        if key in self._specs:
            raise ValueError(f"engine {spec.name} {spec.version} already registered")
        self._specs[key] = spec

    def register_factory(self, name: str, factory: EngineFactory) -> None:
        self._require_known(name)
        self._factories[name] = factory

    def specs(self) -> list[EngineSpec]:
        return [self._specs[key] for key in sorted(self._specs)]

    def is_installed(self, name: str) -> bool:
        return name in self._factories

    def create(self, name: str, model: str, context: int) -> InferenceEngine:
        self._require_known(name)
        factory = self._factories.get(name)
        if factory is None:
            raise EngineNotInstalledError(name)
        return factory(model, context)

    def _require_known(self, name: str) -> None:
        if not any(spec_name == name for spec_name, _ in self._specs):
            raise NotFoundError("engine_not_found", f"Unknown engine {name}.")
