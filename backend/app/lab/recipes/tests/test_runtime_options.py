"""P2.10: runtime options are valid only inside the engine capability snapshot."""

import pytest
from pydantic import ValidationError

from app.lab.engines.capabilities import EngineCapabilities
from app.lab.recipes.runtime import RuntimeOptions, check_runtime_options
from app.lab.recipes.validity import RecipeValidity

CAPS = EngineCapabilities(
    weight_formats=frozenset({"Q4_K_M"}),
    kv_cache_types=frozenset({"f16", "q8_0"}),
    min_gpu_arch={},
    max_token_probabilities=0,
    supports_tool_calls=False,
    cuda_graphs=True,
)
NO_GRAPHS = EngineCapabilities(
    weight_formats=frozenset({"Q4_K_M"}),
    kv_cache_types=frozenset({"f16"}),
    min_gpu_arch={},
    max_token_probabilities=0,
    supports_tool_calls=False,
)


def test_check_given_no_options_is_valid() -> None:
    assert check_runtime_options(RuntimeOptions(), NO_GRAPHS, None) == (
        RecipeValidity(True, ())
    )


def test_check_given_declared_kv_cache_type_is_valid() -> None:
    result = check_runtime_options(RuntimeOptions(kv_cache_type="q8_0"), CAPS, None)

    assert result.valid is True


def test_check_given_kv_cache_type_the_engine_lacks_is_invalid_with_reason() -> None:
    result = check_runtime_options(RuntimeOptions(kv_cache_type="q4_0"), CAPS, None)

    assert result.valid is False
    assert result.reasons == ("The engine does not support the q4_0 KV cache type.",)


def test_check_given_cuda_graphs_on_an_nvidia_gpu_is_valid() -> None:
    result = check_runtime_options(RuntimeOptions(cuda_graphs=True), CAPS, (8, 6))

    assert result.valid is True


def test_check_given_cuda_graphs_the_engine_lacks_is_invalid_with_reason() -> None:
    result = check_runtime_options(RuntimeOptions(cuda_graphs=True), NO_GRAPHS, (8, 6))

    assert result.reasons == ("The engine does not support CUDA graphs.",)


def test_check_given_cuda_graphs_without_an_nvidia_gpu_is_invalid_with_reason() -> None:
    result = check_runtime_options(RuntimeOptions(cuda_graphs=True), CAPS, None)

    assert result.reasons == ("CUDA graphs need an NVIDIA GPU.",)


def test_check_given_several_problems_lists_every_reason() -> None:
    result = check_runtime_options(
        RuntimeOptions(kv_cache_type="q4_0", cuda_graphs=True), NO_GRAPHS, None
    )

    assert len(result.reasons) == 2


def test_runtime_options_given_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        RuntimeOptions.model_validate({"surprise": 1})
