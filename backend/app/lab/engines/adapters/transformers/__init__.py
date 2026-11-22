"""Transformers: in-process PyTorch inference over a safetensors model folder.

`torch` and `transformers` are imported only when an engine is created, so the
discovery of the other adapters never pays for them; without them the engine is
listed but not installed.
"""

from importlib.util import find_spec

from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import InferenceEngine
from app.lab.engines.registry import EngineRegistry

ENGINE_NAME = "transformers"
# shortcut: static version label; the installed library version is not read.
TRANSFORMERS_VERSION = "unversioned"


def transformers_spec() -> EngineSpec:
    return EngineSpec(
        name=ENGINE_NAME,
        version=TRANSFORMERS_VERSION,
        capabilities=EngineCapabilities(
            weight_formats=frozenset({"safetensors"}),
            kv_cache_types=frozenset(),
            min_gpu_arch={},
            max_token_probabilities=20,
            supports_tool_calls=False,
        ),
    )


def factory(model: str, context: int) -> InferenceEngine:
    from app.lab.engines.adapters.transformers.engine import TransformersEngine

    return TransformersEngine(model, context)


def register(registry: EngineRegistry) -> None:
    registry.register(transformers_spec())
    # Not a test fallback: production machines may lack the optional extra.
    if find_spec("torch") is None or find_spec("transformers") is None:
        return
    registry.register_factory(ENGINE_NAME, factory)
