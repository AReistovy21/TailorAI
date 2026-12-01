"""P2.7c: FP8 quantizer plugin on a tiny synthetic safetensors folder."""

import json
import logging
import struct
import sys
from pathlib import Path
from typing import cast

import pytest
import torch
from safetensors import safe_open
from safetensors.torch import save_file

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.lab.quantization.contract import QuantizerPlugin
from app.lab.quantization.fp8.plugin import Fp8Quantizer, build_fp8_plugin
from app.lab.quantization.fp8.tests.fp8_fixtures import (
    BIAS,
    EMBED,
    HEAD,
    LINEAR,
    LINEAR_2,
    NORM,
    FakeJob,
    make_model,
)
from app.lab.recipes.schema import Recipe

RECIPE = Recipe(source_model="org/m", method="fp8", format="fp8")


def plugin_for(tmp_path: Path) -> Fp8Quantizer:
    def resolve(model_id: str) -> Path:
        return tmp_path / "models" / model_id

    plugin = build_fp8_plugin(work_dir=tmp_path / "artifacts", resolve_source=resolve)
    assert plugin is not None
    return plugin


def load(folder: Path) -> dict[str, torch.Tensor]:
    tensors: dict[str, torch.Tensor] = {}
    for shard in sorted(folder.glob("*.safetensors")):
        with safe_open(str(shard), framework="pt") as f:
            for key in f.keys():  # noqa: SIM118  # safe_open has no __iter__
                tensors[key] = f.get_tensor(key)
    return tensors


def run(
    plugin: Fp8Quantizer, recipe: Recipe = RECIPE, job: FakeJob | None = None
) -> Path:
    return plugin.execute(recipe, cast(JobContext, job or FakeJob()))


def test_metadata_declares_fp8_folder_output_on_cpu(tmp_path: Path) -> None:
    plugin = plugin_for(tmp_path)
    meta = plugin.metadata
    assert isinstance(plugin, QuantizerPlugin)
    assert meta.method == "fp8" and meta.label == "FP8"
    assert meta.formats == frozenset({"fp8"})
    assert meta.calibration == "none" and meta.hardware == "cpu"
    assert meta.output == "folder" and meta.typical_seconds > 0


def test_can_handle_only_fp8_method_and_format(tmp_path: Path) -> None:
    plugin = plugin_for(tmp_path)
    assert plugin.can_handle(RECIPE)
    assert not plugin.can_handle(RECIPE.model_copy(update={"format": "Q4_K_M"}))
    assert not plugin.can_handle(RECIPE.model_copy(update={"method": "gguf"}))


@pytest.mark.parametrize("module", ["torch", "safetensors"])
def test_build_given_a_missing_optional_library_returns_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, module: str
) -> None:
    monkeypatch.setitem(sys.modules, module, None)  # `import <module>` now fails
    plugin = build_fp8_plugin(work_dir=tmp_path, resolve_source=lambda m: tmp_path)
    assert plugin is None


def test_execute_casts_linear_weights_to_fp8_with_a_scale(tmp_path: Path) -> None:
    source = make_model(tmp_path / "models" / "org" / "m")
    job = FakeJob()
    out = run(plugin_for(tmp_path), job=job)
    assert out.is_dir() and out.parent == tmp_path / "artifacts"
    tensors = load(out)
    for name in (LINEAR, LINEAR_2):
        assert tensors[name].dtype == torch.float8_e4m3fn
        scale = tensors[f"{name}_scale"]
        assert scale.dtype == torch.float32 and scale.dim() == 0
        assert scale.item() == pytest.approx(
            source[name].float().abs().max().item() / 448
        )
    for name in (NORM, EMBED, BIAS, HEAD):  # never quantized: same dtype and values
        assert tensors[name].dtype == source[name].dtype
        assert torch.equal(tensors[name], source[name])
        assert f"{name}_scale" not in tensors
    assert len([line for line in job.lines if "safetensors" in line]) == 2


def test_execute_given_a_random_matrix_keeps_the_relative_error_small(
    tmp_path: Path,
) -> None:
    source = make_model(tmp_path / "models" / "org" / "m")
    tensors = load(run(plugin_for(tmp_path)))
    restored = tensors[LINEAR].float() * tensors[f"{LINEAR}_scale"]
    original = source[LINEAR].float()
    error = (restored - original).norm() / original.norm()
    assert error.item() < 0.1


def test_execute_writes_config_index_and_tokenizer(tmp_path: Path) -> None:
    make_model(tmp_path / "models" / "org" / "m")
    out = run(plugin_for(tmp_path))
    config = json.loads((out / "config.json").read_text())
    assert config["model_type"] == "llama"
    assert config["quantization_config"] == {
        "quant_method": "fp8",
        "activation_scheme": "dynamic",
    }
    assert (out / "tokenizer.json").read_text() == '{"version": "1.0"}'
    assert not (out / "README.md").exists()
    weight_map = json.loads((out / "model.safetensors.index.json").read_text())[
        "weight_map"
    ]
    assert weight_map[f"{LINEAR}_scale"] == "model-00001-of-00002.safetensors"
    assert weight_map[f"{LINEAR_2}_scale"] == "model-00002-of-00002.safetensors"
    assert f"{NORM}_scale" not in weight_map
    assert set(weight_map) == set(load(out))


def test_execute_never_copies_a_symlinked_file(tmp_path: Path) -> None:
    source = tmp_path / "models" / "org" / "m"
    make_model(source)
    secret = tmp_path / "secret.json"
    secret.write_text("{}")
    try:
        (source / "tokenizer_config.json").symlink_to(secret)
    except OSError:
        pytest.skip("this OS user cannot create symlinks")
    out = run(plugin_for(tmp_path))
    assert not (out / "tokenizer_config.json").exists()


def test_two_recipes_never_share_an_output_folder(tmp_path: Path) -> None:
    make_model(tmp_path / "models" / "org" / "m")
    make_model(tmp_path / "models" / "org" / "n", seed=1)
    plugin = plugin_for(tmp_path)
    first = run(plugin)
    second = run(plugin, RECIPE.model_copy(update={"source_model": "org/n"}))
    assert first != second
    assert first.is_dir() and second.is_dir()


def test_execute_given_a_failure_removes_the_partial_folder(tmp_path: Path) -> None:
    source = tmp_path / "models" / "org" / "m"
    make_model(source)
    (source / "model-00002-of-00002.safetensors").write_bytes(b"broken")
    with pytest.raises(Exception):  # noqa: B017  # any error, the folder must go
        run(plugin_for(tmp_path))
    assert list((tmp_path / "artifacts").iterdir()) == []


def test_execute_given_a_cancel_stops_and_removes_the_folder(tmp_path: Path) -> None:
    make_model(tmp_path / "models" / "org" / "m")
    job = FakeJob(cancel_after=2)
    with pytest.raises(DomainError) as error:
        run(plugin_for(tmp_path), job=job)
    assert error.value.code == "quantization_cancelled"
    assert job.polls == 3  # polled between tensors, stopped at the first "yes"
    assert list((tmp_path / "artifacts").iterdir()) == []


def test_estimate_is_about_half_the_source_weights(tmp_path: Path) -> None:
    source = tmp_path / "models" / "org" / "m"
    make_model(source)
    weights = sum(f.stat().st_size for f in source.glob("*.safetensors"))
    estimate = plugin_for(tmp_path).estimate(RECIPE)
    assert estimate.size_bytes == weights // 2
    assert estimate.seconds == plugin_for(tmp_path).metadata.typical_seconds


def test_verify_accepts_the_output(tmp_path: Path) -> None:
    make_model(tmp_path / "models" / "org" / "m")
    plugin = plugin_for(tmp_path)
    assert plugin.verify(run(plugin)) is True


def test_verify_given_no_quantization_config_is_false(tmp_path: Path) -> None:
    make_model(tmp_path / "models" / "org" / "m")
    plugin = plugin_for(tmp_path)
    out = run(plugin)
    (out / "config.json").write_text(json.dumps({"model_type": "llama"}))
    assert plugin.verify(out) is False


def test_verify_given_no_safetensors_is_false(tmp_path: Path) -> None:
    make_model(tmp_path / "models" / "org" / "m")
    plugin = plugin_for(tmp_path)
    out = run(plugin)
    for shard in out.glob("*.safetensors"):
        shard.unlink()
    assert plugin.verify(out) is False


def test_verify_given_no_fp8_tensor_is_false(tmp_path: Path) -> None:
    folder = tmp_path / "plain"
    folder.mkdir()
    config = {"quantization_config": {"quant_method": "fp8"}}
    (folder / "config.json").write_text(json.dumps(config))
    save_file({"w.weight": torch.ones(2, 2)}, str(folder / "model.safetensors"))
    assert plugin_for(tmp_path).verify(folder) is False


@pytest.mark.parametrize(
    "content", [b"", b"\xff" * 8, struct.pack("<Q", 2) + b"[]", b"\x05\x00"]
)
def test_verify_given_a_bad_header_is_false_and_never_raises(
    tmp_path: Path, content: bytes
) -> None:
    folder = tmp_path / "bad"
    folder.mkdir()
    config = {"quantization_config": {"quant_method": "fp8"}}
    (folder / "config.json").write_text(json.dumps(config))
    (folder / "model.safetensors").write_bytes(content)
    assert plugin_for(tmp_path).verify(folder) is False


def test_verify_given_a_missing_folder_is_false(tmp_path: Path) -> None:
    assert plugin_for(tmp_path).verify(tmp_path / "nope") is False


def test_execute_given_a_verified_folder_already_there_keeps_it(
    tmp_path: Path,
) -> None:
    make_model(tmp_path / "models" / "org" / "m")
    plugin = plugin_for(tmp_path)
    first = run(plugin)
    marker = first / "marker.txt"
    marker.write_text("registered by another run")
    second = run(plugin)
    assert second == first
    assert marker.exists()  # a folder in use is never deleted and rebuilt
    assert [p.name for p in (tmp_path / "artifacts").iterdir()] == [first.name]


def test_execute_reads_a_utf8_config_whatever_the_platform_encoding(
    tmp_path: Path,
) -> None:
    source = tmp_path / "models" / "org" / "m"
    make_model(source)
    (source / "config.json").write_text(
        json.dumps({"model_type": "llama", "note": "caffè ☕"}, ensure_ascii=False),
        encoding="utf-8",
    )
    out = run(plugin_for(tmp_path))
    config = json.loads((out / "config.json").read_text(encoding="utf-8"))
    assert config["note"] == "caffè ☕"


def test_execute_given_an_index_without_weight_map_raises_source_invalid(
    tmp_path: Path,
) -> None:
    source = tmp_path / "models" / "org" / "m"
    make_model(source)
    (source / "model.safetensors.index.json").write_text("{}")
    with pytest.raises(DomainError) as error:
        run(plugin_for(tmp_path))
    assert error.value.code == "source_invalid"


def test_execute_given_a_valid_folder_appearing_meanwhile_keeps_it(
    tmp_path: Path,
) -> None:
    make_model(tmp_path / "models" / "org" / "m")
    plugin = plugin_for(tmp_path)
    first = run(plugin)
    (first / "registered.txt").write_text("registered by the other job")
    aside = first.with_name("aside")
    first.rename(aside)

    class OtherJobFinishesFirst(FakeJob):
        def is_cancelled(self) -> bool:
            if aside.exists():
                aside.rename(first)  # the other job promotes its folder now
            return False

    out = run(plugin, job=OtherJobFinishesFirst())
    assert out == first and (out / "registered.txt").exists()
    assert [p.name for p in (tmp_path / "artifacts").iterdir()] == [first.name]


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("config.json", "{not json"),
        ("config.json", "[1, 2]"),
        ("model.safetensors.index.json", "{not json"),
        ("model.safetensors.index.json", "[]"),
    ],
)
def test_execute_given_a_bad_json_file_raises_source_invalid(
    tmp_path: Path, name: str, content: str
) -> None:
    source = tmp_path / "models" / "org" / "m"
    make_model(source)
    (source / name).write_text(content)
    with pytest.raises(DomainError) as error:
        run(plugin_for(tmp_path))
    assert error.value.code == "source_invalid"
    assert list((tmp_path / "artifacts").iterdir()) == []


def test_execute_given_an_empty_linear_weight_keeps_it_unchanged(
    tmp_path: Path,
) -> None:
    source = tmp_path / "models" / "org" / "m"
    make_model(source)
    empty = "model.layers.2.mlp.up_proj.weight"
    save_file(
        {empty: torch.zeros((0, 8), dtype=torch.bfloat16)},
        str(source / "model-extra.safetensors"),
    )
    tensors = load(run(plugin_for(tmp_path)))
    assert tensors[empty].dtype == torch.bfloat16 and tensors[empty].shape == (0, 8)
    assert f"{empty}_scale" not in tensors


def test_execute_given_an_unexpected_error_logs_it_and_raises_a_clean_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source = tmp_path / "models" / "org" / "m"
    make_model(source)
    (source / "model-00002-of-00002.safetensors").write_bytes(b"broken")
    with caplog.at_level(logging.ERROR), pytest.raises(DomainError) as error:
        run(plugin_for(tmp_path))
    assert error.value.code == "quantization_failed"
    assert "Traceback" in caplog.text
    assert "Traceback" not in error.value.message and "\n" not in error.value.message


def test_estimate_given_a_broken_symlinked_shard_ignores_it(tmp_path: Path) -> None:
    source = tmp_path / "models" / "org" / "m"
    make_model(source)
    weights = sum(f.stat().st_size for f in source.glob("*.safetensors"))
    try:
        (source / "gone.safetensors").symlink_to(source / "missing")
    except OSError:
        pytest.skip("symlinks are not allowed on this machine")
    assert plugin_for(tmp_path).estimate(RECIPE).size_bytes == weights // 2


def test_verify_given_a_symlinked_shard_is_false(tmp_path: Path) -> None:
    make_model(tmp_path / "models" / "org" / "m")
    plugin = plugin_for(tmp_path)
    out = run(plugin)
    for shard in sorted(out.glob("*.safetensors")):
        real = tmp_path / shard.name
        shard.rename(real)
        try:
            shard.symlink_to(real)
        except OSError:
            pytest.skip("symlinks are not allowed on this machine")
    assert plugin.verify(out) is False
