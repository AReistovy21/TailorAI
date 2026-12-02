"""Issue 75: where a candidate runs, which dtype it uses and whether it fits (by hand).

The memory estimate is `parameters * bytes per value * 1.2`; the 1.2 leaves room for
the activations and the CUDA context.
"""

from pathlib import Path

import pytest
import torch
from safetensors.torch import save_file

from app.core.errors import DomainError
from app.lab.evaluation.sources.policy import (
    check_bytes_fit,
    check_fits,
    count_parameters,
    count_safetensors_bytes,
    default_dtype,
    pick_device,
)


def test_pick_device_prefers_cuda_when_there_is_one() -> None:
    assert pick_device(cuda_available=True) == "cuda"
    assert pick_device(cuda_available=False) == "cpu"


def test_default_dtype_is_bfloat16_on_the_gpu_and_float32_on_the_cpu() -> None:
    assert default_dtype("cuda") == "bfloat16"
    assert default_dtype("cpu") == "float32"


def test_default_dtype_given_another_device_raises() -> None:
    with pytest.raises(DomainError) as error:
        default_dtype("tpu")
    assert error.value.code == "device_invalid"


def test_check_fits_given_enough_free_memory_passes() -> None:
    # 1e9 values in bfloat16 (2 bytes) is 2e9 bytes, with overhead 2.4e9
    check_fits(parameters=1_000_000_000, dtype="bfloat16", free_bytes=3_000_000_000)


def test_check_fits_given_too_little_free_memory_raises_with_both_sizes() -> None:
    with pytest.raises(DomainError) as error:
        check_fits(parameters=1_000_000_000, dtype="bfloat16", free_bytes=2_000_000_000)
    assert error.value.code == "model_too_big"
    assert "MiB" in error.value.message


def test_check_fits_boundary_is_exact() -> None:
    # 1000 float32 values: 4000 bytes, with overhead 4800
    check_fits(parameters=1000, dtype="float32", free_bytes=4800)
    with pytest.raises(DomainError):
        check_fits(parameters=1000, dtype="float32", free_bytes=4799)


def test_check_fits_given_an_unknown_dtype_raises() -> None:
    with pytest.raises(DomainError) as error:
        check_fits(parameters=10, dtype="int3", free_bytes=10**9)
    assert error.value.code == "dtype_invalid"


def test_count_parameters_sums_every_tensor_of_every_shard(tmp_path: Path) -> None:
    # shapes (2, 3) = 6, (4,) = 4 and a scalar () = 1 in one shard, (5,) = 5 in another
    save_file(
        {
            "a": torch.zeros(2, 3),
            "b": torch.zeros(4),
            "s": torch.tensor(1.0),
        },
        str(tmp_path / "model-1.safetensors"),
    )
    save_file({"c": torch.zeros(5)}, str(tmp_path / "model-2.safetensors"))
    assert count_parameters(tmp_path) == 16


def test_count_parameters_given_no_safetensors_raises(tmp_path: Path) -> None:
    with pytest.raises(DomainError) as error:
        count_parameters(tmp_path)
    assert error.value.code == "source_invalid"


def test_check_bytes_fit_boundary_is_exact() -> None:
    # 1000 bytes with 1.2 overhead is 1200 bytes
    check_bytes_fit(model_bytes=1000, free_bytes=1200)
    with pytest.raises(DomainError) as error:
        check_bytes_fit(model_bytes=1000, free_bytes=1199)
    assert error.value.code == "model_too_big"
    assert "MiB" in error.value.message


def test_count_safetensors_bytes_uses_each_tensor_dtype_and_shape(
    tmp_path: Path,
) -> None:
    # shard 1: (2, 3) int32 = 6 * 4 = 24 B, (4,) bfloat16 = 4 * 2 = 8 B
    # shard 2: (5,) float32 = 5 * 4 = 20 B; total = 52 B
    save_file(
        {
            "qweight": torch.zeros(2, 3, dtype=torch.int32),
            "scales": torch.zeros(4, dtype=torch.bfloat16),
        },
        str(tmp_path / "model-1.safetensors"),
    )
    save_file(
        {"bias": torch.zeros(5, dtype=torch.float32)},
        str(tmp_path / "model-2.safetensors"),
    )
    assert count_safetensors_bytes(tmp_path) == 52


def test_count_safetensors_bytes_given_no_safetensors_raises(tmp_path: Path) -> None:
    with pytest.raises(DomainError) as error:
        count_safetensors_bytes(tmp_path)
    assert error.value.code == "source_invalid"


def test_count_safetensors_bytes_given_unknown_dtype_raises(tmp_path: Path) -> None:
    header = b'{"w":{"dtype":"F4","shape":[4],"data_offsets":[0,2]}}'
    (tmp_path / "model.safetensors").write_bytes(
        len(header).to_bytes(8, "little") + header
    )
    with pytest.raises(DomainError) as error:
        count_safetensors_bytes(tmp_path)
    assert error.value.code == "source_invalid"
