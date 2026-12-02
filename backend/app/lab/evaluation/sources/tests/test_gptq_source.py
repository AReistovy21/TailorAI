"""P3.2e (issue 74): AutoRound GPTQ folders load for evaluation with auto_round.

The folders come from our real AutoRound plugins on a tiny Llama wide enough for the
group size 128. Without auto_round (the shared venv) GPTQ stays `source_unsupported`;
AWQ is refused everywhere (no backend installs on Windows, see docs/steps/P3.2e.md).
"""

import importlib.util
import json
import random
from pathlib import Path
from typing import cast

import pytest
import torch
from safetensors.torch import save_file

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.lab.evaluation.metrics.compare import Comparison, compare
from app.lab.evaluation.reference.builder import build_reference
from app.lab.evaluation.reference.parquet import read_reference
from app.lab.evaluation.sources.fp8 import check_supported, is_gptq_config
from app.lab.evaluation.sources.tests.test_transformers_source import (
    WORDS,
    _save_tiny_llama,
)
from app.lab.evaluation.sources.transformers_source import TransformersLogitsSource
from app.lab.quantization.fp8.tests.fp8_fixtures import FakeJob
from app.lab.quantization.llmc.plugin import build_llmc_plugins
from app.lab.recipes.schema import Recipe

_rng = random.Random(0)
TOKENS = [_rng.randrange(2, len(WORDS)) for _ in range(96)]
GPTQ = {"quantization_config": {"quant_method": "gptq", "bits": 4}}

needs_auto_round_and_cuda = pytest.mark.skipif(
    importlib.util.find_spec("auto_round") is None or not torch.cuda.is_available(),
    reason="needs auto_round (the gpu extra) and a CUDA GPU to make the GPTQ folder",
)


def test_gptq_config_is_detected() -> None:
    assert is_gptq_config({"quantization_config": {"quant_method": "gptq"}})
    assert not is_gptq_config({"quantization_config": {"quant_method": "awq"}})
    assert not is_gptq_config({})


def _no_library(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *args: None)


def _library(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name, *args: object() if name == "auto_round" else None,
    )


def test_gptq_without_auto_round_is_refused_naming_the_library(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _no_library(monkeypatch)
    with pytest.raises(DomainError) as error:
        check_supported(GPTQ)
    assert error.value.code == "source_unsupported"
    assert "gptq" in error.value.message
    assert "auto-round" in error.value.message


def test_gptq_with_auto_round_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    _library(monkeypatch)
    check_supported(GPTQ)


@pytest.mark.parametrize("method", ["awq", "bitsandbytes"])
def test_other_methods_are_refused_even_with_auto_round(
    method: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _library(monkeypatch)
    with pytest.raises(DomainError) as error:
        check_supported({"quantization_config": {"quant_method": method}})
    assert error.value.code == "source_unsupported"
    assert method in error.value.message


def test_source_on_a_gptq_folder_without_auto_round_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = _save_tiny_llama(tmp_path / "gptq", seed=3)
    config = (folder / "config.json").read_text(encoding="utf-8")
    (folder / "config.json").write_text(
        config.replace("{", '{"quantization_config": {"quant_method": "gptq"},', 1),
        encoding="utf-8",
    )
    _no_library(monkeypatch)
    with pytest.raises(DomainError) as error:
        TransformersLogitsSource(folder, "cpu")
    assert error.value.code == "source_unsupported"
    assert "auto-round" in error.value.message


@pytest.mark.skipif(
    not torch.cuda.is_available(), reason="needs a CUDA GPU; run on a machine with one"
)
def test_on_cuda_a_gptq_folder_larger_than_free_memory_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "gptq"
    folder.mkdir()
    (folder / "config.json").write_text(json.dumps(GPTQ), encoding="utf-8")
    # 1000 int32 values = 4000 bytes (4800 with 1.2x overhead); as bfloat16 it is 2400
    save_file(
        {"qweight": torch.zeros(1000, dtype=torch.int32)},
        str(folder / "model.safetensors"),
    )
    _library(monkeypatch)
    monkeypatch.setattr(torch.cuda, "mem_get_info", lambda *_: (3000, 6 * 2**30))
    with pytest.raises(DomainError) as error:
        TransformersLogitsSource(folder, "cuda")
    assert error.value.code == "model_too_big"


@pytest.fixture(scope="module")
def float_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    # 1 layer of width 256: AutoRound skips layers narrower than its group size 128
    return _save_tiny_llama(
        tmp_path_factory.mktemp("tiny-llama-wide"),
        seed=3,
        hidden_size=256,
        intermediate_size=512,
        num_hidden_layers=1,
        num_attention_heads=4,
        num_key_value_heads=4,
        max_position_embeddings=1024,
    )


@pytest.fixture(scope="module", params=[4, 8], ids=["w4a16", "w8a16"])
def gptq_dir(
    request: pytest.FixtureRequest,
    float_dir: Path,
    tmp_path_factory: pytest.TempPathFactory,
) -> Path:
    if importlib.util.find_spec("auto_round") is None or not torch.cuda.is_available():
        pytest.skip("needs auto_round (the gpu extra) and a CUDA GPU")
    bits = cast(int, request.param)
    data = tmp_path_factory.mktemp("calibration") / "calib.txt"
    words = random.Random(1)
    data.write_text(" ".join(words.choice(WORDS[2:]) for _ in range(512 * 8)))
    plugins = build_llmc_plugins(
        tmp_path_factory.mktemp("artifacts"), lambda _: float_dir, lambda _: data
    )
    method = f"autoround-w{bits}a16-gptq"
    (plugin,) = (p for p in plugins if p.metadata.method == method)
    recipe = Recipe(
        source_model="org/m", method=method, format="gptq", calibration_dataset="c"
    )
    return plugin.execute(recipe, cast(JobContext, FakeJob()))


def _compare(
    float_dir: Path, candidate_dir: Path, device: str, tmp: Path
) -> Comparison:
    reference = TransformersLogitsSource(float_dir, device)
    candidate: TransformersLogitsSource | None = None
    try:
        path = tmp / f"ref-{device}.parquet"
        build_reference(
            reference,
            TOKENS,
            path,
            model_id="tiny",
            dataset_hash="d" * 64,
            k=5,
            window=32,
        )
        candidate = TransformersLogitsSource(candidate_dir, device)
        return compare(read_reference(path), candidate, TOKENS)
    finally:
        reference.close()
        if candidate is not None:
            candidate.close()


@needs_auto_round_and_cuda
@pytest.mark.parametrize("device", ["cpu", "cuda"])
def test_compare_gptq_candidate_with_the_float_reference(
    device: str, float_dir: Path, gptq_dir: Path, tmp_path: Path
) -> None:
    result = _compare(float_dir, gptq_dir, device, tmp_path)
    assert 1e-9 < result.kl.mean < 1e-2  # a real but small quantization error
    assert result.top1_agreement >= 0.9
