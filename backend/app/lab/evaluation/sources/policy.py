"""Where a `LogitsSource` runs, in which dtype, and whether its model fits there."""

from pathlib import Path

from app.core.errors import DomainError
from app.lab.quantization.safetensors_header import tensor_headers

_DEFAULT_DTYPES = {"cuda": "bfloat16", "cpu": "float32"}
_ITEMSIZE = {"float32": 4, "bfloat16": 2, "float16": 2}
_OVERHEAD = 1.2  # room for the activations and the CUDA context
_MIB = 2**20


def pick_device(cuda_available: bool) -> str:
    return "cuda" if cuda_available else "cpu"


def default_dtype(device: str) -> str:
    """bfloat16 on the GPU, float32 on the CPU (bfloat16 is slow there)."""
    if device not in _DEFAULT_DTYPES:
        raise DomainError("device_invalid", f"Unknown device {device!r}.")
    return _DEFAULT_DTYPES[device]


def check_fits(parameters: int, dtype: str, free_bytes: int) -> None:
    """Raise `model_too_big` when `parameters` in `dtype` need more than is free."""
    if dtype not in _ITEMSIZE:
        raise DomainError("dtype_invalid", f"Unknown dtype {dtype!r}.")
    needed = parameters * _ITEMSIZE[dtype] * _OVERHEAD
    if needed > free_bytes:
        raise DomainError(
            "model_too_big",
            f"The model needs about {needed / _MIB:.0f} MiB and only"
            f" {free_bytes / _MIB:.0f} MiB are free on the device.",
        )


def count_parameters(folder: Path) -> int:
    """Number of values in every safetensors shard of `folder`, from the headers."""
    shards = sorted(folder.glob("*.safetensors"))
    if not shards:
        raise DomainError("source_invalid", "The model has no safetensors files.")
    total = 0
    for shard in shards:
        try:
            headers = tensor_headers(shard)
        except (OSError, ValueError) as exc:
            raise DomainError(
                "source_invalid", f"{shard.name} is not a safetensors file."
            ) from exc
        for entry in headers.values():
            shape = entry.get("shape") if isinstance(entry, dict) else None
            if not isinstance(shape, list):
                raise DomainError("source_invalid", f"{shard.name} has a bad header.")
            size = 1
            for dim in shape:
                size *= int(dim)
            total += size
    return total
