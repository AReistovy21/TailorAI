"""Read the FP8 folders of our plugin (`quantization/fp8`) by dequantizing in memory.

Each linear weight is `float8_e4m3fn` with a float32 `<name>_scale`, and
`weight ~ fp8 * scale`. The artifact is never converted in place (its SHA-256 and the
vLLM layout would break). Caveat: this measures the weight quantization error only;
the activation quantization of `activation_scheme: dynamic` is seen only when the
real engine (vLLM) runs the model.
"""

import importlib.util
from collections.abc import Mapping
from typing import Any

import torch

from app.core.errors import DomainError

_SCALE_SUFFIX = "_scale"


def _quant_method(config: Mapping[str, Any]) -> str | None:
    quant = config.get("quantization_config")
    if not isinstance(quant, dict):
        return None
    method = quant.get("quant_method")
    return str(method) if method is not None else None


def is_fp8_config(config: Mapping[str, Any]) -> bool:
    return _quant_method(config) == "fp8"


def is_gptq_config(config: Mapping[str, Any]) -> bool:
    return _quant_method(config) == "gptq"


def check_supported(config: Mapping[str, Any]) -> None:
    """Plain, FP8 and (with auto_round) GPTQ folders load here; others are refused.

    AWQ stays refused: its backends (gptqmodel, autoawq, auto-round-lib) do not
    install on Windows and auto_round's fallback fails at forward (P3.2e).
    """
    method = _quant_method(config)
    if method is None or method == "fp8":
        return
    if method != "gptq":
        raise DomainError(
            "source_unsupported",
            f"Models quantized with {method} cannot be evaluated here yet.",
        )
    # find_spec, not import: importing auto_round is slow
    if importlib.util.find_spec("auto_round") is None:
        raise DomainError(
            "source_unsupported",
            "Models quantized with gptq need the auto-round library (the gpu extra).",
        )


def dequantize_fp8_state(state: Mapping[str, torch.Tensor]) -> dict[str, torch.Tensor]:
    """`fp8 * scale` in float32 for each FP8 weight; scales dropped; the rest as is."""
    fp8_keys = {k for k, v in state.items() if v.dtype == torch.float8_e4m3fn}
    out: dict[str, torch.Tensor] = {}
    for key, value in state.items():
        if key.endswith(_SCALE_SUFFIX) and key.removesuffix(_SCALE_SUFFIX) in fp8_keys:
            continue  # a scale; a model's own `*_scale` tensor is kept
        if key not in fp8_keys:
            out[key] = value
            continue
        scale = state.get(key + _SCALE_SUFFIX)
        if scale is None:
            raise DomainError("source_invalid", f"The FP8 weight {key} has no scale.")
        out[key] = value.float() * scale.float()
    return out
