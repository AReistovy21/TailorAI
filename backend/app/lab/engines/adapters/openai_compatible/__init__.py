"""OpenAI-compatible servers (Ollama, LM Studio, SGLang, ExLlamaV2) on this machine."""

import logging
import os

from app.lab.engines.adapters.openai_compatible.endpoint import (
    EndpointNotLocalError,
    validate_local_base_url,
)
from app.lab.engines.adapters.openai_compatible.engine import OpenAICompatibleEngine
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import InferenceEngine
from app.lab.engines.registry import EngineRegistry

ENGINE_NAME = "openai-compatible"
BASE_URL_ENV = "OPENAI_COMPATIBLE_BASE_URL"

logger = logging.getLogger(__name__)

SPEC = EngineSpec(
    name=ENGINE_NAME,
    version="unversioned",
    capabilities=EngineCapabilities(
        weight_formats=frozenset({"server-defined"}),
        kv_cache_types=frozenset(),
        min_gpu_arch={},
        max_token_probabilities=5,  # the OpenAI completions API limit
        supports_tool_calls=False,
    ),
)


def register(registry: EngineRegistry) -> None:
    registry.register(SPEC)
    base_url = os.environ.get(BASE_URL_ENV)
    if not base_url:
        return
    try:
        validate_local_base_url(base_url)
    except EndpointNotLocalError:
        logger.warning("%s is not a loopback URL; engine not installed", BASE_URL_ENV)
        return

    def factory(model: str, context: int) -> InferenceEngine:
        # shortcut: the server owns its context window;
        # upgrade when a server needs it passed
        return OpenAICompatibleEngine(base_url, model)

    registry.register_factory(ENGINE_NAME, factory)
