"""Values of the engine manager: catalog, installed engines, sessions."""

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

API_STYLES = ("llama_cpp", "openai", "custom")
PLACEHOLDERS = ("model_path", "port", "gpu_layers", "ctx_size")

# Registry engine names (`engines/registry.py`) served by each installed `api_style`.
# `"managed"` is the adapter that serves whatever the manager runs, so it matches every
# installed engine; `"custom"` has no other registry adapter.
_REGISTRY_ENGINES_BY_API_STYLE: dict[str, frozenset[str]] = {
    "llama_cpp": frozenset({"llama.cpp", "managed"}),
    "openai": frozenset({"vllm", "openai-compatible", "managed"}),
    "custom": frozenset({"managed"}),
}


class Provider(StrEnum):
    GITHUB = "github"
    UV = "uv"
    DOCKER = "docker"
    LOCAL = "local"


@dataclass(frozen=True)
class Asset:
    url: str
    sha256: str
    executable: str  # relative path of the main executable inside the archive


@dataclass(frozen=True)
class CatalogEntry:
    id: str
    name: str
    provider: Provider
    version: str
    supported_formats: tuple[str, ...]
    launch_args_template: tuple[str, ...]
    health_endpoint: str
    api_style: str
    # github: one asset per platform key ("windows-x86_64", "linux-x86_64", ...)
    assets: Mapping[str, Asset] = field(default_factory=dict)
    # uv: pinned packages ("vllm==0.6.3") and the console script they install
    packages: tuple[str, ...] = ()
    executable: str | None = None  # uv: script name; local: absolute path
    image: str | None = None  # docker


@dataclass(frozen=True)
class InstalledEngine:
    """The content of `engine.json`."""

    id: str
    name: str
    provider: Provider
    version: str
    supported_formats: tuple[str, ...]
    executable_path: str  # docker: the image
    launch_args_template: tuple[str, ...]
    health_endpoint: str
    api_style: str


@dataclass(frozen=True)
class InferenceConfig:
    model_path: str
    port: int
    gpu_layers: int = 0
    context_size: int = 4096
    extra_flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class EngineSession:
    id: uuid.UUID
    engine_id: str
    base_url: str  # OpenAI-compatible, http://127.0.0.1:<port>/v1
    port: int
    model_path: str
    api_style: str | None = None


def registry_engines_for_api_style(api_style: str) -> frozenset[str]:
    """Return the registry engine names served by an installed engine's `api_style`."""
    return _REGISTRY_ENGINES_BY_API_STYLE.get(api_style, frozenset())


def session_matches_profile_engine(session: EngineSession, profile_engine: str) -> bool:
    """Return True when the running session's engine serves `profile_engine`."""
    if session.engine_id == profile_engine:
        return True
    if session.api_style is None:
        return False
    return profile_engine in registry_engines_for_api_style(session.api_style)
