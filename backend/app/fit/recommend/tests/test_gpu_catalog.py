"""GpuCatalog: static, versioned GPU physics, validated at startup, never overridden."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.settings import DEFAULT_FIT_GPU_CATALOG_PATH
from app.fit.recommend.gpu_catalog import GpuCatalog

GPU = {
    "gpu_id": "x",
    "name": "X",
    "vram_gb": 24,
    "memory_bandwidth_gbs": 300,
    "fp16_tensor_tflops": 100,
    "fp16_tflops_basis": "printed",
    "source_url": "https://example.com/x",
}


def _write(tmp_path: Path, catalog: dict[str, object]) -> Path:
    path = tmp_path / "gpu_catalog.json"
    path.write_text(json.dumps(catalog), encoding="utf-8")
    return path


def test_repository_catalog_is_valid_and_every_gpu_cites_a_vendor_page() -> None:
    catalog = GpuCatalog.load(DEFAULT_FIT_GPU_CATALOG_PATH)

    assert catalog.version
    assert all(
        gpu.source_url.startswith("https://www.nvidia.com/") for gpu in catalog.gpus
    )
    h100 = catalog.get("h100-sxm")
    assert h100 is not None
    assert (h100.memory_bandwidth_gbs, h100.fp16_tensor_tflops) == (3350, 989.5)


def test_load_given_valid_file_returns_lookup_by_id(tmp_path: Path) -> None:
    catalog = GpuCatalog.load(_write(tmp_path, {"version": "2026.11.1", "gpus": [GPU]}))

    gpu = catalog.get("x")
    assert gpu is not None
    assert gpu.vram_gb == 24
    assert catalog.get("missing") is None


@pytest.mark.parametrize(
    "gpu",
    [
        {**GPU, "memory_bandwidth_gbs": 0},
        {**GPU, "fp16_tensor_tflops": -1},
        {**GPU, "source_url": "http://insecure"},
        {**GPU, "hourly_price": 1.2},  # marketplace data is rejected, not ignored
        {k: v for k, v in GPU.items() if k != "memory_bandwidth_gbs"},
    ],
)
def test_load_given_malformed_gpu_fails_at_startup(
    tmp_path: Path, gpu: dict[str, object]
) -> None:
    with pytest.raises(ValidationError):
        GpuCatalog.load(_write(tmp_path, {"version": "2026.11.1", "gpus": [gpu]}))


def test_load_given_duplicate_ids_or_bad_version_fails(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        GpuCatalog.load(_write(tmp_path, {"version": "2026.11.1", "gpus": [GPU, GPU]}))
    with pytest.raises(ValidationError):
        GpuCatalog.load(_write(tmp_path, {"version": "latest", "gpus": [GPU]}))


def test_loaded_catalog_cannot_be_overwritten_at_runtime(tmp_path: Path) -> None:
    catalog = GpuCatalog.load(_write(tmp_path, {"version": "2026.11.1", "gpus": [GPU]}))
    gpu = catalog.gpus[0]

    with pytest.raises(ValidationError):
        gpu.memory_bandwidth_gbs = 1
    with pytest.raises(ValidationError):
        gpu.fp16_tensor_tflops = 1
    with pytest.raises(ValidationError):
        catalog.gpus = ()
