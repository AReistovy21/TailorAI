"""Issue 75: the device and dtype policy used by `TransformersLogitsSource`."""

from pathlib import Path

import numpy as np
import pytest
import torch

from app.core.errors import DomainError
from app.lab.evaluation.metrics.compare import compare
from app.lab.evaluation.reference.builder import build_reference
from app.lab.evaluation.reference.parquet import read_reference
from app.lab.evaluation.sources.tests.test_transformers_source import (
    TOKENS,
    _save_tiny_llama,
)
from app.lab.evaluation.sources.transformers_source import TransformersLogitsSource

needs_cuda = pytest.mark.skipif(
    not torch.cuda.is_available(), reason="needs a CUDA GPU; run on a machine with one"
)


@pytest.fixture(scope="module")
def model_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _save_tiny_llama(tmp_path_factory.mktemp("tiny-llama"), seed=3)


def test_no_device_without_cuda_picks_the_cpu_in_float32(
    model_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    source = TransformersLogitsSource(model_dir)
    try:
        assert source.dtype == "float32"
        assert source.logits(TOKENS[:3]).shape == (3, 10)
    finally:
        source.close()


def test_explicit_dtype_is_the_one_exposed(model_dir: Path) -> None:
    source = TransformersLogitsSource(model_dir, "cpu", dtype="bfloat16")
    try:
        assert source.dtype == "bfloat16"
    finally:
        source.close()


def test_compare_against_a_reference_in_another_dtype_is_refused(
    model_dir: Path, tmp_path: Path
) -> None:
    reference_source = TransformersLogitsSource(model_dir, "cpu", dtype="float32")
    path = tmp_path / "ref.parquet"
    try:
        build_reference(
            reference_source,
            TOKENS,
            path,
            model_id="tiny",
            dataset_hash="d" * 64,
            k=4,
            window=6,
        )
    finally:
        reference_source.close()
    candidate = TransformersLogitsSource(model_dir, "cpu", dtype="bfloat16")
    try:
        with pytest.raises(DomainError) as error:
            compare(read_reference(path), candidate, TOKENS)
    finally:
        candidate.close()
    assert error.value.code == "dtype_mismatch"


@needs_cuda
def test_on_cuda_a_model_larger_than_the_free_memory_is_refused(
    model_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # the tiny model has ~21k parameters, about 50 KB in bfloat16: 1 KB free is short
    monkeypatch.setattr(torch.cuda, "mem_get_info", lambda *_: (1024, 6 * 2**30))
    with pytest.raises(DomainError) as error:
        TransformersLogitsSource(model_dir, "cuda")
    assert error.value.code == "model_too_big"


@needs_cuda
def test_on_cuda_the_model_is_on_the_gpu_in_bfloat16_and_matches_the_cpu(
    model_dir: Path,
) -> None:
    on_cpu = TransformersLogitsSource(model_dir, "cpu")
    on_gpu = TransformersLogitsSource(model_dir)
    try:
        model = on_gpu._model  # the only way to see where the weights are
        assert isinstance(model, torch.nn.Module)
        assert {p.device.type for p in model.parameters()} == {"cuda"}
        assert {p.dtype for p in model.parameters()} == {torch.bfloat16}
        assert on_gpu.dtype == "bfloat16"
        gpu_logits, cpu_logits = on_gpu.logits(TOKENS), on_cpu.logits(TOKENS)
    finally:
        on_gpu.close()
        on_cpu.close()
    # bfloat16 keeps 8 bits of mantissa (relative step 2**-8 ~ 4e-3) on weights and
    # activations through 2 layers; the logits of this tiny model are below 0.3 in
    # absolute value and the measured gap is 2.1e-3, so 2e-2 leaves a 10x margin
    # and is still far below a real change
    np.testing.assert_allclose(gpu_logits, cpu_logits, atol=2e-2)
