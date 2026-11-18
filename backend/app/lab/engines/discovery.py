"""Finds the engine adapters in a package and lets each one register itself."""

import importlib
import logging
import pkgutil
from types import ModuleType

from app.lab.engines.contract import EngineRegistrar
from app.lab.engines.registry import EngineRegistry

logger = logging.getLogger(__name__)


def discover_adapters(registry: EngineRegistry, package: ModuleType) -> None:
    """Call `register(registry)` of every sub-package; a broken adapter is skipped."""
    for module_info in sorted(
        pkgutil.iter_modules(package.__path__), key=lambda m: m.name
    ):
        qualified = f"{package.__name__}.{module_info.name}"
        try:
            module = importlib.import_module(qualified)
            register: EngineRegistrar | None = getattr(module, "register", None)
            if register is None:
                logger.warning(
                    "engine adapter %s has no register(); skipped", qualified
                )
                continue
            register(registry)
        except Exception:
            logger.warning(
                "engine adapter %s failed to load; skipped", qualified, exc_info=True
            )
