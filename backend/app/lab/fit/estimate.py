"""Pure fit estimate: memory needed, layers on the GPU and decode speed."""

import math
from dataclasses import dataclass
from enum import StrEnum

from app.lab.engines.capabilities import DEFAULT_MEMORY_OVERHEAD_BYTES
from app.lab.fit.weights import WeightSizer


class Verdict(StrEnum):
    ALL_GPU = "all_gpu"
    HYBRID = "hybrid"
    TOO_BIG = "too_big"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class FitOptions:
    context: int = 4096
    kv_bits: int = 16
    overhead_bytes: int = DEFAULT_MEMORY_OVERHEAD_BYTES


@dataclass(frozen=True)
class ModelShape:
    num_hidden_layers: int
    num_key_value_heads: int
    head_dim: int
    weights: WeightSizer
    total_parameters: int | None
    active_parameters: int | None


@dataclass(frozen=True)
class MachineShape:
    gpu_free_bytes: int
    gpu_bandwidth_gbs: float | None
    ram_bytes: int
    ram_bandwidth_gbs: float
    disk_free_bytes: int


@dataclass(frozen=True)
class FitEstimate:
    verdict: Verdict
    weight_bytes: int | None
    kv_cache_bytes: int
    overhead_bytes: int
    required_bytes: int | None
    gpu_layers: int
    total_layers: int
    tokens_per_second: float | None
    disk_ok: bool | None
    reason: str | None
    estimated: bool = True


def estimate_fit(
    model: ModelShape, machine: MachineShape, options: FitOptions
) -> FitEstimate:
    """Raises `ValueError` on context or kv_bits <= 0, or overhead_bytes < 0."""
    if options.context <= 0 or options.kv_bits <= 0 or options.overhead_bytes < 0:
        raise ValueError("context and kv_bits must be > 0, overhead_bytes >= 0")
    layers = model.num_hidden_layers
    kv = (
        2
        * layers
        * model.num_key_value_heads
        * model.head_dim
        * options.context
        * options.kv_bits
        // 8
    )
    weights = model.weights.weight_bytes()
    if weights is None:
        return FitEstimate(
            verdict=Verdict.UNKNOWN,
            weight_bytes=None,
            kv_cache_bytes=kv,
            overhead_bytes=options.overhead_bytes,
            required_bytes=None,
            gpu_layers=0,
            total_layers=layers,
            tokens_per_second=None,
            disk_ok=None,
            reason="The weight size is unknown: pick a weight file.",
        )
    required = weights + kv + options.overhead_bytes
    verdict, gpu_layers = _placement(required, weights + kv, layers, machine, options)
    speed = (
        None
        if verdict is Verdict.TOO_BIG
        else _tokens_per_second(model, machine, weights, gpu_layers)
    )
    return FitEstimate(
        verdict=verdict,
        weight_bytes=weights,
        kv_cache_bytes=kv,
        overhead_bytes=options.overhead_bytes,
        required_bytes=required,
        gpu_layers=gpu_layers,
        total_layers=layers,
        tokens_per_second=speed,
        disk_ok=machine.disk_free_bytes >= weights,
        reason=None,
    )


def _placement(
    required: int,
    model_bytes: int,
    layers: int,
    machine: MachineShape,
    options: FitOptions,
) -> tuple[Verdict, int]:
    gpu_free = machine.gpu_free_bytes
    if gpu_free > 0 and required <= gpu_free:
        return Verdict.ALL_GPU, layers
    if required <= gpu_free + machine.ram_bytes:
        budget = max(0, gpu_free - options.overhead_bytes)
        return Verdict.HYBRID, math.floor(layers * budget / model_bytes)
    return Verdict.TOO_BIG, 0


# shortcut: the KV cache read per token is ignored; upgrade when long contexts matter
def _tokens_per_second(
    model: ModelShape, machine: MachineShape, weights: int, gpu_layers: int
) -> float | None:
    gpu_bandwidth = machine.gpu_bandwidth_gbs
    if gpu_layers > 0 and gpu_bandwidth is None:
        return None
    read = float(weights)
    total, active = model.total_parameters, model.active_parameters
    if total and active is not None and active != total:
        read = weights * (active / total)
    layers = model.num_hidden_layers
    per_layer = read / layers
    seconds = (layers - gpu_layers) * per_layer / (machine.ram_bandwidth_gbs * 1e9)
    if gpu_bandwidth is not None:
        seconds += gpu_layers * per_layer / (gpu_bandwidth * 1e9)
    return 1 / seconds if seconds > 0 else None  # empty file: no speed to report
