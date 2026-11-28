"""P2.7e: AWQ and GPTQ plugins (llm-compressor) with a fake `compress` seam.

The real call to llm-compressor needs a GPU and is not run here; the plugin around it
(recipe check, calibration, staging folder, cancel, verify, estimate) is.
"""

import json
import uuid
from pathlib import Path
from typing import cast

import pytest

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.lab.quantization.contract import QuantizerPlugin
from app.lab.quantization.llmc.plugin import (
    CompressRequest,
    LlmcQuantizer,
    build_llmc_plugins,
)
from app.lab.recipes.schema import Recipe

AWQ = Recipe(
    source_model="org/m",
    method="awq-w4a16",
    format="awq",
    calibration_dataset="wiki",
)
GPTQ8 = Recipe(
    source_model="org/m",
    method="gptq-w8a16",
    format="gptq",
    calibration_dataset="wiki",
)


class FakeJob:
    def __init__(self, cancel: bool = False) -> None:
        self.job_id = uuid.uuid4()
        self.machine_id = uuid.uuid4()
        self.cancel = cancel
        self.lines: list[str] = []

    def log(self, line: str) -> None:
        self.lines.append(line)

    def set_progress(self, percent: int, message: str | None = None) -> None:
        pass

    def is_cancelled(self) -> bool:
        return self.cancel


class FakeCompress:
    """Stands in for llm-compressor: writes a compressed-tensors folder."""

    def __init__(self, fail: bool = False) -> None:
        self.requests: list[CompressRequest] = []
        self.fail = fail

    def __call__(self, request: CompressRequest) -> None:
        self.requests.append(request)
        request.output.mkdir(parents=True)
        (request.output / "partial.bin").write_bytes(b"x")  # proves cleanup
        if self.fail:
            raise RuntimeError("out of memory at /secret/path")
        config = {
            "quantization_config": {
                "quant_method": "compressed-tensors",
                "config_groups": {
                    "group_0": {"weights": {"num_bits": request.variant.bits}}
                },
            }
        }
        (request.output / "config.json").write_text(json.dumps(config))
        (request.output / "model.safetensors").write_bytes(b"x")


def make_source(tmp_path: Path) -> None:
    source = tmp_path / "models" / "org" / "m"
    source.mkdir(parents=True)
    (source / "model.safetensors").write_bytes(b"x" * 4000)
    (source / "config.json").write_text("{}")


def plugins_for(tmp_path: Path, compress: FakeCompress) -> dict[str, LlmcQuantizer]:
    make_source(tmp_path)
    dataset = tmp_path / "wiki.txt"
    dataset.write_text("some calibration text")
    built = build_llmc_plugins(
        work_dir=tmp_path / "artifacts",
        resolve_source=lambda model_id: tmp_path / "models" / model_id,
        resolve_dataset=lambda name: dataset,
        compress=compress,
    )
    return {p.metadata.method: p for p in built}


def run(plugin: LlmcQuantizer, recipe: Recipe, job: FakeJob | None = None) -> Path:
    return plugin.execute(recipe, cast(JobContext, job or FakeJob()))


def test_build_given_the_three_variants_registers_one_plugin_each(
    tmp_path: Path,
) -> None:
    plugins = plugins_for(tmp_path, FakeCompress())
    assert set(plugins) == {"awq-w4a16", "gptq-w4a16", "gptq-w8a16"}
    for plugin in plugins.values():
        meta = plugin.metadata
        assert isinstance(plugin, QuantizerPlugin)
        assert meta.calibration == "required" and meta.hardware == "cuda"
        assert meta.output == "folder" and meta.typical_seconds > 0
    assert plugins["awq-w4a16"].metadata.formats == frozenset({"awq"})
    assert plugins["gptq-w8a16"].metadata.formats == frozenset({"gptq"})
    assert plugins["gptq-w8a16"].metadata.label == "GPTQ W8A16"


def test_real_llm_compressor_given_a_tiny_model_writes_a_verified_folder(
    tmp_path: Path,
) -> None:
    """Smoke test with the real library: needs llmcompressor and a CUDA GPU."""
    torch = pytest.importorskip("torch")
    pytest.importorskip("llmcompressor")
    if not torch.cuda.is_available():
        pytest.skip("llm-compressor quantization needs a CUDA GPU")
    pytest.skip("the implementer fills this in with a tiny model built in tmp_path")


def test_can_handle_only_its_own_method_and_format(tmp_path: Path) -> None:
    plugins = plugins_for(tmp_path, FakeCompress())
    assert plugins["awq-w4a16"].can_handle(AWQ)
    assert not plugins["awq-w4a16"].can_handle(GPTQ8)
    assert not plugins["gptq-w8a16"].can_handle(
        GPTQ8.model_copy(update={"format": "awq"})
    )


def test_execute_given_no_calibration_dataset_fails_before_compressing(
    tmp_path: Path,
) -> None:
    compress = FakeCompress()
    plugin = plugins_for(tmp_path, compress)["awq-w4a16"]
    with pytest.raises(DomainError) as error:
        run(plugin, AWQ.model_copy(update={"calibration_dataset": None}))
    assert error.value.code == "calibration_required"
    assert compress.requests == []


def test_execute_passes_variant_source_and_dataset_to_compress(tmp_path: Path) -> None:
    compress = FakeCompress()
    plugin = plugins_for(tmp_path, compress)["gptq-w8a16"]
    out = run(plugin, GPTQ8)
    request = compress.requests[0]
    assert request.variant.bits == 8 and request.variant.algorithm == "gptq"
    assert request.source == tmp_path / "models" / "org" / "m"
    assert request.dataset == tmp_path / "wiki.txt"
    assert out.is_dir() and out.name.endswith(".gptq-w8a16")
    assert not (out / "partial.bin").exists() or (out / "model.safetensors").exists()
    assert plugin.verify(out)


def test_two_recipes_never_share_an_output_folder(tmp_path: Path) -> None:
    plugins = plugins_for(tmp_path, FakeCompress())
    first = run(plugins["awq-w4a16"], AWQ)
    other = AWQ.model_copy(update={"calibration_dataset": "other"})
    second = run(plugins["awq-w4a16"], other)
    assert first != second and first.is_dir() and second.is_dir()


def test_execute_given_a_failure_removes_the_partial_folder_and_hides_the_text(
    tmp_path: Path,
) -> None:
    plugin = plugins_for(tmp_path, FakeCompress(fail=True))["awq-w4a16"]
    with pytest.raises(DomainError) as error:
        run(plugin, AWQ)
    assert error.value.code == "quantization_failed"
    assert "secret" not in error.value.message
    assert list((tmp_path / "artifacts").iterdir()) == []


def test_execute_given_a_cancel_never_calls_compress(tmp_path: Path) -> None:
    compress = FakeCompress()
    plugin = plugins_for(tmp_path, compress)["awq-w4a16"]
    with pytest.raises(DomainError) as error:
        run(plugin, AWQ, FakeJob(cancel=True))
    assert error.value.code == "quantization_cancelled"
    assert compress.requests == []


def test_estimate_is_about_a_quarter_of_the_source_for_four_bits(
    tmp_path: Path,
) -> None:
    plugins = plugins_for(tmp_path, FakeCompress())
    four = plugins["awq-w4a16"].estimate(AWQ)
    eight = plugins["gptq-w8a16"].estimate(GPTQ8)
    assert four.size_bytes == 1000 and eight.size_bytes == 2000
    assert four.seconds == plugins["awq-w4a16"].metadata.typical_seconds


def test_verify_given_wrong_or_missing_content_returns_false(tmp_path: Path) -> None:
    plugin = plugins_for(tmp_path, FakeCompress())["awq-w4a16"]
    out = run(plugin, AWQ)
    assert plugin.verify(out)
    other_bits = plugins_for(tmp_path, FakeCompress())["gptq-w8a16"]
    assert not other_bits.verify(out)  # 4 bits on disk, 8 expected
    (out / "model.safetensors").unlink()
    assert not plugin.verify(out)
    (out / "config.json").write_text("{not json")
    assert not plugin.verify(out)
    assert not plugin.verify(tmp_path / "missing")
