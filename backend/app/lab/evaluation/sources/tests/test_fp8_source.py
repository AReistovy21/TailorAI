"""Issue 73: evaluate the FP8 folder our own plugin writes, dequantized in memory.

The FP8 folder is made by the real `Fp8Quantizer` from a tiny random Llama; no file
of the artifact is ever changed. This measures the weight quantization error only:
the dynamic activation quantization is seen only when vLLM runs the model.
"""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import numpy as np
import pytest
import torch
from safetensors import safe_open
from transformers import LlamaConfig, LlamaForCausalLM

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.lab.evaluation.metrics.compare import compare
from app.lab.evaluation.reference.builder import build_reference
from app.lab.evaluation.reference.parquet import read_reference
from app.lab.evaluation.sources.tests.test_transformers_source import (
    TOKENS,
    _save_tiny_llama,
)
from app.lab.evaluation.sources.transformers_source import TransformersLogitsSource
from app.lab.quantization.fp8.plugin import build_fp8_plugin
from app.lab.quantization.fp8.tests.fp8_fixtures import FakeJob
from app.lab.recipes.schema import Recipe

needs_cuda = pytest.mark.skipif(
    not torch.cuda.is_available(), reason="needs a CUDA GPU; run on a machine with one"
)


@pytest.fixture(scope="module")
def model_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _save_tiny_llama(tmp_path_factory.mktemp("tiny-llama"), seed=3)


@pytest.fixture(scope="module")
def fp8_dir(model_dir: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    plugin = build_fp8_plugin(
        work_dir=tmp_path_factory.mktemp("artifacts"),
        resolve_source=lambda _: model_dir,
    )
    assert plugin is not None
    recipe = Recipe(source_model="org/m", method="fp8", format="fp8")
    return plugin.execute(recipe, cast(JobContext, FakeJob()))


@pytest.fixture
def fp8_source(fp8_dir: Path) -> Iterator[TransformersLogitsSource]:
    created = TransformersLogitsSource(fp8_dir, "cpu")
    yield created
    created.close()


def _dequantized_by_hand(folder: Path) -> LlamaForCausalLM:
    """The original architecture with every FP8 weight replaced by `fp8 * scale`."""
    config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    config.pop("quantization_config")
    model = LlamaForCausalLM(LlamaConfig(**config))
    state: dict[str, torch.Tensor] = {}
    for shard in folder.glob("*.safetensors"):
        with safe_open(str(shard), framework="pt") as f:
            state |= {key: f.get_tensor(key) for key in f.keys()}  # noqa: SIM118
    weights = {
        key: value.float() * state[f"{key}_scale"]
        if value.dtype == torch.float8_e4m3fn
        else value
        for key, value in state.items()
        if not key.endswith("_scale")
    }
    model.load_state_dict(weights, strict=False)
    model.tie_weights()
    model.train(False)
    return model


def test_fp8_folder_has_fp8_weights_to_dequantize(fp8_dir: Path) -> None:
    config = json.loads((fp8_dir / "config.json").read_text(encoding="utf-8"))
    assert config["quantization_config"]["quant_method"] == "fp8"


def test_fp8_source_runs_on_the_cpu_in_float32(
    fp8_source: TransformersLogitsSource,
) -> None:
    assert fp8_source.dtype == "float32"
    logits = fp8_source.logits(TOKENS)
    assert logits.dtype == np.float32
    assert np.isfinite(logits).all()


def test_fp8_source_weights_are_fp8_times_scale_of_the_file(
    fp8_source: TransformersLogitsSource, fp8_dir: Path
) -> None:
    expected_model = _dequantized_by_hand(fp8_dir)
    with torch.inference_mode():
        expected = expected_model(torch.tensor([TOKENS])).logits[0].numpy()
    np.testing.assert_allclose(fp8_source.logits(TOKENS), expected, atol=1e-6)


def test_fp8_source_does_not_change_the_artifact(fp8_dir: Path) -> None:
    before = {p.name: p.read_bytes() for p in fp8_dir.iterdir()}
    TransformersLogitsSource(fp8_dir, "cpu").close()
    assert {p.name: p.read_bytes() for p in fp8_dir.iterdir()} == before


def test_compare_fp8_candidate_with_the_original_reference(
    model_dir: Path, fp8_source: TransformersLogitsSource, tmp_path: Path
) -> None:
    original = TransformersLogitsSource(model_dir, "cpu")
    path = tmp_path / "ref.parquet"
    try:
        build_reference(
            original,
            TOKENS,
            path,
            model_id="tiny",
            dataset_hash="d" * 64,
            k=4,
            window=6,
        )
    finally:
        original.close()
    result = compare(read_reference(path), fp8_source, TOKENS)
    # measured on this tiny model (seed 3): mean KL 7.6e-7, p99 2.1e-6, top-1 12/12.
    # A per-tensor e4m3 scale keeps 3 bits of mantissa, so the logits move a little
    # but the top token does not: KL above float32 noise (1e-9) and under 1e-4
    # (about 100x the measured mean), top-1 at least 11 of 12 (one near tie).
    assert 1e-9 < result.kl.mean < 1e-4
    assert result.top1_agreement >= 11 / 12


def test_awq_folder_is_refused_with_a_clear_error(
    model_dir: Path, tmp_path: Path
) -> None:
    folder = tmp_path / "awq"
    folder.mkdir()
    for file in model_dir.iterdir():
        (folder / file.name).write_bytes(file.read_bytes())
    config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    config["quantization_config"] = {"quant_method": "awq", "bits": 4}
    (folder / "config.json").write_text(json.dumps(config), encoding="utf-8")
    with pytest.raises(DomainError) as error:
        TransformersLogitsSource(folder, "cpu")
    assert error.value.code == "source_unsupported"
    assert "awq" in error.value.message


def test_fp8_folder_missing_a_weight_is_source_invalid(
    fp8_dir: Path, tmp_path: Path
) -> None:
    from safetensors.torch import save_file

    folder = tmp_path / "broken"
    folder.mkdir()
    for file in fp8_dir.iterdir():
        if not file.name.endswith(".safetensors"):
            (folder / file.name).write_bytes(file.read_bytes())
    for shard in fp8_dir.glob("*.safetensors"):
        with safe_open(str(shard), framework="pt") as f:
            kept = {
                key: f.get_tensor(key)
                for key in f.keys()  # noqa: SIM118
                if "layers.1.mlp.down_proj" not in key
            }
        save_file(kept, str(folder / shard.name), metadata={"format": "pt"})
    with pytest.raises(DomainError) as error:
        TransformersLogitsSource(folder, "cpu")
    assert error.value.code == "source_invalid"


@needs_cuda
def test_fp8_source_on_cuda_runs_in_bfloat16(fp8_dir: Path) -> None:
    on_gpu = TransformersLogitsSource(fp8_dir)
    try:
        assert on_gpu.dtype == "bfloat16"
        logits = on_gpu.logits(TOKENS)
    finally:
        on_gpu.close()
    assert np.isfinite(logits).all()
