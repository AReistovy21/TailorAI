"""Issue 73: load the FP8 folder of our plugin by dequantizing in memory.

The plugin writes each linear weight as `float8_e4m3fn` plus a float32 `<name>_scale`
(`weight ~ fp8 * scale`). The values below are exactly representable in e4m3, so the
expected results are worked out on paper.
"""

import importlib.util

import pytest
import torch

from app.core.errors import DomainError
from app.lab.evaluation.sources.fp8 import (
    check_supported,
    dequantize_fp8_state,
    is_fp8_config,
)


def fp8(values: list[list[float]]) -> torch.Tensor:
    return torch.tensor(values).to(torch.float8_e4m3fn)


def test_dequantize_multiplies_the_fp8_weight_by_its_scale() -> None:
    state = {
        "layer.weight": fp8([[1.0, 2.0], [-0.5, 0.25]]),
        "layer.weight_scale": torch.tensor(0.5),
    }
    out = dequantize_fp8_state(state)
    assert out["layer.weight"].dtype == torch.float32
    assert out["layer.weight"].tolist() == [[0.5, 1.0], [-0.25, 0.125]]


def test_dequantize_drops_the_scale_keys() -> None:
    state = {"a.weight": fp8([[1.0]]), "a.weight_scale": torch.tensor(2.0)}
    assert set(dequantize_fp8_state(state)) == {"a.weight"}


def test_dequantize_leaves_the_other_tensors_untouched() -> None:
    norm = torch.tensor([1.0, 2.0], dtype=torch.bfloat16)
    state = {
        "a.weight": fp8([[1.0]]),
        "a.weight_scale": torch.tensor(1.0),
        "norm.weight": norm,
    }
    out = dequantize_fp8_state(state)
    assert out["norm.weight"].dtype == torch.bfloat16
    assert out["norm.weight"].tolist() == [1.0, 2.0]


def test_dequantize_given_an_fp8_weight_without_scale_raises() -> None:
    with pytest.raises(DomainError) as error:
        dequantize_fp8_state({"a.weight": fp8([[1.0]])})
    assert error.value.code == "source_invalid"


def test_is_fp8_config_reads_the_quantization_method() -> None:
    assert is_fp8_config({"quantization_config": {"quant_method": "fp8"}})
    assert not is_fp8_config({"quantization_config": {"quant_method": "gptq"}})
    assert not is_fp8_config({})


def test_check_supported_accepts_plain_and_fp8_folders() -> None:
    check_supported({})
    check_supported({"quantization_config": {"quant_method": "fp8"}})


@pytest.mark.parametrize("method", ["awq", "gptq", "bitsandbytes"])
def test_check_supported_refuses_the_other_methods_with_a_clear_error(
    method: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # as in the shared venv: no auto_round (gptq loads only with it, see P3.2e)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *args: None)
    with pytest.raises(DomainError) as error:
        check_supported({"quantization_config": {"quant_method": method}})
    assert error.value.code == "source_unsupported"
    assert method in error.value.message
