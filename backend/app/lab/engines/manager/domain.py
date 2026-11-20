"""Values of the engine manager: what the catalog offers, what is installed, what runs."""

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

API_STYLES = ("llama_cpp", "openai", "custom")
PLACEHOLDERS = ("model_path", "port", "gpu_layers", "ctx_size")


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
