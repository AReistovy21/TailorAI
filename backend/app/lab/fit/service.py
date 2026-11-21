"""Composes the Hub, the machine and the hardware into a fit estimate."""

from collections.abc import Mapping
from uuid import UUID

from app.core.errors import NotFoundError
from app.lab.catalog.domain import ModelRequirements
from app.lab.catalog.service import read_requirements
from app.lab.fit.estimate import (
    FitEstimate,
    FitOptions,
    MachineShape,
    ModelShape,
    estimate_fit,
)
from app.lab.fit.weights import FileSize, Unquantized, WeightSizer
from app.lab.hardware.domain import Hardware
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.service import get_hardware
from app.lab.hardware.store import ProfileStore
from app.lab.hf_connector.client import HubClient
from app.lab.hf_connector.service import InvalidConfigError
from app.lab.machines.target import resolve_machine_target

# shortcut: no RAM bandwidth probe yet; upgrade when the profiler reads it
DEFAULT_RAM_BANDWIDTH_GBS = 50.0


def estimate_for_model(
    client: HubClient,
    probe: HardwareProbe,
    store: ProfileStore,
    table: Mapping[str, float],
    model_id: str,
    *,
    weight_file: str | None,
    machine_id: UUID | None,
    options: FitOptions,
) -> FitEstimate:
    resolve_machine_target(machine_id)
    requirements = read_requirements(client, model_id)
    weights: WeightSizer = Unquantized(requirements.total_parameters, 16)
    if weight_file is not None:
        sizes = {f.name: f.size_bytes for f in requirements.weight_files}
        if weight_file not in sizes:
            raise NotFoundError(
                "weight_file_not_found", "The model has no such weight file."
            )
        weights = FileSize(sizes[weight_file])
    machine = machine_shape(get_hardware(probe, store, table))
    return estimate_requirements(requirements, machine, weights, options)


def estimate_requirements(
    requirements: ModelRequirements,
    machine: MachineShape,
    weights: WeightSizer,
    options: FitOptions,
) -> FitEstimate:
    """Raises `InvalidConfigError` when the model shape is unknown (no config.json)."""
    layers, kv_heads = requirements.num_hidden_layers, requirements.num_key_value_heads
    head_dim = requirements.head_dim
    if layers is None or kv_heads is None or head_dim is None:
        raise InvalidConfigError("model shape unknown: no usable config.json")
    model = ModelShape(
        num_hidden_layers=layers,
        num_key_value_heads=kv_heads,
        head_dim=head_dim,
        weights=weights,
        total_parameters=requirements.total_parameters,
        active_parameters=requirements.active_parameters,
    )
    return estimate_fit(model, machine, options)


def machine_shape(hardware: Hardware) -> MachineShape:
    gpu = max(hardware.gpus, key=lambda g: g.vram_free_mb, default=None)
    return MachineShape(
        gpu_free_bytes=gpu.vram_free_mb * 1024**2 if gpu else 0,
        gpu_bandwidth_gbs=gpu.memory_bandwidth_gbs if gpu else None,
        ram_bytes=hardware.ram_total_bytes,
        ram_bandwidth_gbs=DEFAULT_RAM_BANDWIDTH_GBS,
        disk_free_bytes=hardware.disk_free_bytes,
    )
