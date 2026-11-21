"""Builds the manager for the app and lets `/generate` use a started engine."""

import atexit
from pathlib import Path

from app.lab.engines.adapters.openai_compatible.engine import (
    OpenAICompatibleEngine,
    served_model,
)
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import InferenceEngine
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.manager.catalog import load_catalog
from app.lab.engines.manager.downloader import UrllibDownloader
from app.lab.engines.manager.factory import ProviderFactory
from app.lab.engines.manager.host import real_host
from app.lab.engines.manager.manager import EngineManager
from app.lab.engines.registry import EngineRegistry

MANAGED_ENGINE = "managed"
LOCAL_DIR_NAME = "engines-local"  # the only folder local engines may live in
_SPEC = EngineSpec(
    name=MANAGED_ENGINE,
    version="unversioned",
    capabilities=EngineCapabilities(
        weight_formats=frozenset({"server-defined"}),
        kv_cache_types=frozenset(),
        min_gpu_arch={},
        max_token_probabilities=5,  # the OpenAI completions API limit
        supports_tool_calls=False,
        serves_own_model=True,
    ),
)


def build_manager(data_dir: Path) -> EngineManager:
    host = real_host()
    engines_dir = data_dir / "engines"
    local_dir = data_dir / LOCAL_DIR_NAME
    local_dir.mkdir(parents=True, exist_ok=True)
    manager = EngineManager(
        engines_dir,
        data_dir / "models",
        load_catalog(),
        ProviderFactory(engines_dir, host, UrllibDownloader(), local_dir),
        host,
    )
    atexit.register(manager.stop_engine)  # no engine or container outlives the app
    return manager


def register_managed_engine(registry: EngineRegistry, manager: EngineManager) -> None:
    """/generate uses the engine the manager started; none running = not installed."""
    registry.register(_SPEC)

    def factory(model: str, context: int) -> InferenceEngine:
        sessions = manager.list_sessions()
        if not sessions:
            raise EngineNotInstalledError(MANAGED_ENGINE)
        base_url = sessions[-1].base_url
        # The session serves one model: ask it its name (llama-server answers the
        # host path, vLLM the path it was started with); the given one is a fallback.
        # shortcut: the manager runs one engine at a time; the server owns its context
        return OpenAICompatibleEngine(base_url, served_model(base_url) or model)

    registry.register_factory(MANAGED_ENGINE, factory)
