"""P1.12: the pure compatibility rule, cases computed by hand."""

import pytest

from app.lab.compatibility.rule import (
    Compatibility,
    check_compatibility,
    weight_format_of,
)
from app.lab.engines.capabilities import EngineCapabilities

GGUF = EngineCapabilities(
    weight_formats=frozenset({"Q4_K_M", "Q8_0", "F16"}),
    kv_cache_types=frozenset({"f16"}),
    min_gpu_arch={},
    max_token_probabilities=20,
    supports_tool_calls=False,
)
# FP8 needs Ada/Hopper (8.9) in this fixture; AWQ needs Turing (7.5).
VLLM = EngineCapabilities(
    weight_formats=frozenset({"AWQ", "GPTQ", "FP8", "safetensors"}),
    kv_cache_types=frozenset({"fp8"}),
    min_gpu_arch={"FP8": (8, 9), "AWQ": (7, 5)},
    max_token_probabilities=20,
    supports_tool_calls=True,
)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("m-Q4_K_M.gguf", "Q4_K_M"),
        ("Llama-3-8B-Instruct.Q8_0.gguf", "Q8_0"),
        ("model-f16.gguf", "F16"),
        ("Meta-Llama-3.1-8B-IQ4_XS.gguf", "IQ4_XS"),
        ("model.gguf", None),
        ("model.safetensors", "safetensors"),
        ("model-00001-of-00002.safetensors", "safetensors"),
        ("pytorch_model.bin", None),
    ],
)
def test_weight_format_of_given_a_file_name_returns_the_format(
    name: str, expected: str | None
) -> None:
    assert weight_format_of(name) == expected


def test_check_given_a_declared_format_is_enabled() -> None:
    assert check_compatibility(GGUF, "Q4_K_M", None) == Compatibility(True, None)


def test_check_given_an_undeclared_format_is_blocked_with_a_reason() -> None:
    result = check_compatibility(GGUF, "safetensors", None)

    assert result.enabled is False
    assert (
        result.blocked_reason == "The engine does not support the safetensors format."
    )


def test_check_given_an_unreadable_format_is_enabled() -> None:
    assert check_compatibility(GGUF, None, (6, 1)) == Compatibility(True, None)


def test_check_given_a_gpu_below_the_minimum_is_blocked_with_a_reason() -> None:
    result = check_compatibility(VLLM, "FP8", (8, 6))

    assert result.enabled is False
    assert result.blocked_reason == (
        "FP8 needs CUDA compute capability 8.9 or higher, this GPU has 8.6."
    )


@pytest.mark.parametrize("arch", [(8, 9), (9, 0)])
def test_check_given_a_gpu_at_or_above_the_minimum_is_enabled(
    arch: tuple[int, int],
) -> None:
    assert check_compatibility(VLLM, "FP8", arch).enabled is True


def test_check_given_an_unknown_architecture_never_blocks() -> None:
    assert check_compatibility(VLLM, "FP8", None) == Compatibility(True, None)


def test_check_given_a_format_without_a_minimum_ignores_the_architecture() -> None:
    assert check_compatibility(VLLM, "GPTQ", (5, 0)).enabled is True
