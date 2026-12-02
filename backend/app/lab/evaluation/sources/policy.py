"""Where a `LogitsSource` runs, in which dtype, and whether its model fits there."""

from collections.abc import Iterator
from pathlib import Path

from app.core.errors import DomainError
from app.lab.quantization.safetensors_header import tensor_headers

_DEFAULT_DTYPES = {"cuda": "bfloat16", "cpu": "float32"}
_ITEMSIZE = {"float32": 4, "bfloat16": 2, "float16": 2}
_SAFETENSORS_ITEMSIZE = {
    "BOOL": 1,
    "U8": 1,
    "I8": 1,
    "F8_E4M3": 1,
    "F8_E5M2": 1,
    "U16": 2,
    "I16": 2,
    "F16": 2,
    "BF16": 2,
    "U32": 4,
    "I32": 4,
    "F32": 4,
    "U64": 8,
    "I64": 8,
    "F64": 8,
}
_OVERHEAD = 1.2  # room for the activations and the CUDA context
_MIB = 2**20


def pick_device(cuda_available: bool) -> str:
    return "cuda" if cuda_available else "cpu"


def default_dtype(device: str) -> str:
    """bfloat16 on the GPU, float32 on the CPU (bfloat16 is slow there)."""
    if device not in _DEFAULT_DTYPES:
        raise DomainError("device_invalid", f"Unknown device {device!r}.")
    return _DEFAULT_DTYPES[device]


def check_bytes_fit(model_bytes: int, free_bytes: int) -> None:
    """Raise `model_too_big` when `model_bytes` with overhead need more than is free."""
    needed = model_bytes * _OVERHEAD
    if needed > free_bytes:
        raise DomainError(
            "model_too_big",
            f"The model needs about {needed / _MIB:.0f} MiB and only"
            f" {free_bytes / _MIB:.0f} MiB are free on the device.",
        )


def check_fits(parameters: int, dtype: str, free_bytes: int) -> None:
    """Raise `model_too_big` when `parameters` in `dtype` need more than is free."""
    if dtype not in _ITEMSIZE:
        raise DomainError("dtype_invalid", f"Unknown dtype {dtype!r}.")
    check_bytes_fit(parameters * _ITEMSIZE[dtype], free_bytes)


def _iter_tensor_headers(folder: Path) -> Iterator[tuple[str, dict[str, object]]]:
    shards = sorted(folder.glob("*.safetensors"))
    if not shards:
        raise DomainError("source_invalid", "The model has no safetensors files.")
    for shard in shards:
        try:
            headers = tensor_headers(shard)
        except (OSError, ValueError) as exc:
            raise DomainError(
                "source_invalid", f"{shard.name} is not a safetensors file."
            ) from exc
        for entry in headers.values():
            if not isinstance(entry, dict):
                raise DomainError("source_invalid", f"{shard.name} has a bad header.")
            yield shard.name, entry


def _tensor_elements(shard_name: str, entry: dict[str, object]) -> int:
    shape = entry.get("shape")
    if not isinstance(shape, list):
        raise DomainError("source_invalid", f"{shard_name} has a bad header.")
    size = 1
    for dim in shape:
        size *= int(dim)
    return size


def count_parameters(folder: Path) -> int:
    """Number of values in every safetensors shard of `folder`, from the headers."""
    return sum(
        _tensor_elements(shard_name, entry)
        for shard_name, entry in _iter_tensor_headers(folder)
    )


def count_safetensors_bytes(folder: Path) -> int:
    """Bytes of every tensor in every safetensors shard of `folder`, from headers."""
    total = 0
    for shard_name, entry in _iter_tensor_headers(folder):
        dtype = entry.get("dtype")
        if not isinstance(dtype, str) or dtype not in _SAFETENSORS_ITEMSIZE:
            raise DomainError(
                "source_invalid", f"{shard_name} has an unknown dtype {dtype!r}."
            )
        total += _tensor_elements(shard_name, entry) * _SAFETENSORS_ITEMSIZE[dtype]
    return total
