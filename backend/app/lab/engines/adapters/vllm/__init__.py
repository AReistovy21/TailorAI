"""vLLM: declares the engine and, when `vllm` is installed, its factory.

The binary is the file named by env `VLLM_PATH`, else `vllm` on PATH; without it the
engine is listed but not installed.
"""

import os
import shutil
from pathlib import Path

from app.lab.engines.adapters.vllm.engine import VLLMEngine
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import InferenceEngine
from app.lab.engines.registry import EngineRegistry

ENGINE_NAME = "vllm"
BINARY_ENV = "VLLM_PATH"
# shortcut: static version label, the binary is not asked for its version;
# the detection job reads the real one.
VLLM_VERSION = "unversioned"


def find_binary() -> list[str] | None:
    configured = os.environ.get(BINARY_ENV)
    if configured and Path(configured).is_file():
        return [configured]
    found = shutil.which("vllm")
    return [found] if found else None


def vllm_spec() -> EngineSpec:
    return EngineSpec(
        name=ENGINE_NAME,
        version=VLLM_VERSION,
        capabilities=EngineCapabilities(
            weight_formats=frozenset({"awq", "gptq", "fp8"}),
            kv_cache_types=frozenset({"auto", "fp8"}),
            min_gpu_arch={"awq": (7, 5), "gptq": (7, 0), "fp8": (8, 9)},
            max_token_probabilities=20,
            supports_tool_calls=False,
            cuda_graphs=True,
        ),
    )


def register(registry: EngineRegistry) -> None:
    registry.register(vllm_spec())
    command = find_binary()
    if command is None:
        return

    def factory(model: str, context: int) -> InferenceEngine:
        return VLLMEngine(model, context, command=command)

    registry.register_factory(ENGINE_NAME, factory)
