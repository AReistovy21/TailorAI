"""P2.7e: AutoRound plugins (AWQ and GPTQ layouts) with a fake `compress` seam.

The real call to AutoRound needs a GPU and is not run here; the plugin around it
(recipe check, calibration, staging folder, cancel, verify, estimate) is.
"""

import importlib.util
import json
import logging
import threading
import time
import uuid
from pathlib import Path
from typing import cast

import pytest
import torch
from safetensors.torch import save_file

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
    method="autoround-w4a16-awq",
    format="awq",
    calibration_dataset="wiki",
)
GPTQ8 = Recipe(
    source_model="org/m",
    method="autoround-w8a16-gptq",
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


QWEIGHT = "model.layers.0.self_attn.q_proj.qweight"


def write_safetensors(path: Path, name: str = QWEIGHT) -> None:
    """A real, minimal safetensors file holding one int32 tensor called `name`."""
    save_file({name: torch.zeros((2, 2), dtype=torch.int32)}, str(path))


class FakeCompress:
    """Stands in for AutoRound: a flat quantization_config and a packed qweight."""

    def __init__(self, fail: bool = False, tensor: str = QWEIGHT) -> None:
        self.requests: list[CompressRequest] = []
        self.fail = fail
        self.tensor = tensor

    def __call__(self, request: CompressRequest) -> None:
        self.requests.append(request)
        request.output.mkdir(parents=True)
        (request.output / "partial.bin").write_bytes(b"x")  # proves cleanup
        if self.fail:
            raise RuntimeError("out of memory at /secret/path")
        config = {
            "quantization_config": {
                "quant_method": request.variant.format,
                "bits": request.variant.bits,
            }
        }
        (request.output / "config.json").write_text(json.dumps(config))
        write_safetensors(request.output / "model.safetensors", self.tensor)


def make_source(tmp_path: Path) -> None:
    source = tmp_path / "models" / "org" / "m"
    source.mkdir(parents=True, exist_ok=True)  # test_verify_... builds twice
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
    assert set(plugins) == {
        "autoround-w4a16-awq",
        "autoround-w4a16-gptq",
        "autoround-w8a16-gptq",
    }
    for plugin in plugins.values():
        meta = plugin.metadata
        assert isinstance(plugin, QuantizerPlugin)
        assert meta.calibration == "required" and meta.hardware == "cuda"
        assert meta.output == "folder" and meta.typical_seconds > 0
    assert plugins["autoround-w4a16-awq"].metadata.formats == frozenset({"awq"})
    assert plugins["autoround-w8a16-gptq"].metadata.formats == frozenset({"gptq"})
    label = plugins["autoround-w8a16-gptq"].metadata.label
    assert label == "AutoRound W8A16 (GPTQ format)"


def test_real_auto_round_given_a_tiny_model_writes_a_verified_folder(
    tmp_path: Path,
) -> None:
    """Smoke test with the real library: needs auto_round and a CUDA GPU."""
    torch = pytest.importorskip("torch")
    pytest.importorskip("auto_round")
    if not torch.cuda.is_available():
        pytest.skip("AutoRound quantization needs a CUDA GPU")
    transformers = pytest.importorskip("transformers")
    from tokenizers import Tokenizer, models, pre_tokenizers, trainers

    words = [f"w{i}" for i in range(300)]
    text = " ".join(words[(i * 7) % 300] for i in range(6000))  # ~12 windows
    tokenizer = Tokenizer(models.WordLevel(unk_token="<unk>"))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    tokenizer.train_from_iterator(
        [text], trainers.WordLevelTrainer(special_tokens=["<unk>", "<s>", "</s>"])
    )
    source = tmp_path / "models" / "org" / "tiny"
    transformers.PreTrainedTokenizerFast(
        tokenizer_object=tokenizer, unk_token="<unk>", bos_token="<s>", eos_token="</s>"
    ).save_pretrained(source)
    config = transformers.LlamaConfig(
        vocab_size=tokenizer.get_vocab_size(),
        hidden_size=256,
        intermediate_size=512,
        num_hidden_layers=1,
        num_attention_heads=4,
        num_key_value_heads=4,
    )
    torch.manual_seed(0)
    transformers.LlamaForCausalLM(config).save_pretrained(source)
    dataset = tmp_path / "calib.txt"
    dataset.write_text(text)
    plugins = {
        p.metadata.method: p
        for p in build_llmc_plugins(
            work_dir=tmp_path / "artifacts",
            resolve_source=lambda model_id: tmp_path / "models" / model_id,
            resolve_dataset=lambda name: dataset,
        )
    }
    for method, fmt in (
        ("autoround-w4a16-awq", "awq"),
        ("autoround-w4a16-gptq", "gptq"),
    ):
        recipe = Recipe(
            source_model="org/tiny", method=method, format=fmt, calibration_dataset="c"
        )
        out = run(plugins[method], recipe)
        assert plugins[method].verify(out), sorted(p.name for p in out.iterdir())
    assert [p.name for p in source.parent.iterdir()] == ["tiny"]  # nothing leaked


def test_can_handle_only_its_own_method_and_format(tmp_path: Path) -> None:
    plugins = plugins_for(tmp_path, FakeCompress())
    assert plugins["autoround-w4a16-awq"].can_handle(AWQ)
    assert not plugins["autoround-w4a16-awq"].can_handle(GPTQ8)
    assert not plugins["autoround-w8a16-gptq"].can_handle(
        GPTQ8.model_copy(update={"format": "awq"})
    )


def test_execute_given_no_calibration_dataset_fails_before_compressing(
    tmp_path: Path,
) -> None:
    compress = FakeCompress()
    plugin = plugins_for(tmp_path, compress)["autoround-w4a16-awq"]
    with pytest.raises(DomainError) as error:
        run(plugin, AWQ.model_copy(update={"calibration_dataset": None}))
    assert error.value.code == "calibration_required"
    assert compress.requests == []


def test_execute_passes_variant_source_and_dataset_to_compress(tmp_path: Path) -> None:
    compress = FakeCompress()
    plugin = plugins_for(tmp_path, compress)["autoround-w8a16-gptq"]
    out = run(plugin, GPTQ8)
    request = compress.requests[0]
    assert request.variant.bits == 8 and request.variant.format == "gptq"
    assert request.source == tmp_path / "models" / "org" / "m"
    assert request.dataset == tmp_path / "wiki.txt"
    assert out.is_dir() and out.name.endswith(".autoround-w8a16-gptq")
    # the staging folder was renamed: only the final folder is left
    assert [p.name for p in (tmp_path / "artifacts").iterdir()] == [out.name]
    assert plugin.verify(out)


def test_two_recipes_never_share_an_output_folder(tmp_path: Path) -> None:
    plugins = plugins_for(tmp_path, FakeCompress())
    first = run(plugins["autoround-w4a16-awq"], AWQ)
    other = AWQ.model_copy(update={"calibration_dataset": "other"})
    second = run(plugins["autoround-w4a16-awq"], other)
    assert first != second and first.is_dir() and second.is_dir()


def test_execute_given_a_failure_removes_the_partial_folder_and_hides_the_text(
    tmp_path: Path,
) -> None:
    plugin = plugins_for(tmp_path, FakeCompress(fail=True))["autoround-w4a16-awq"]
    with pytest.raises(DomainError) as error:
        run(plugin, AWQ)
    assert error.value.code == "quantization_failed"
    assert "secret" not in error.value.message
    assert list((tmp_path / "artifacts").iterdir()) == []


def test_execute_given_a_cancel_never_calls_compress(tmp_path: Path) -> None:
    compress = FakeCompress()
    plugin = plugins_for(tmp_path, compress)["autoround-w4a16-awq"]
    with pytest.raises(DomainError) as error:
        run(plugin, AWQ, FakeJob(cancel=True))
    assert error.value.code == "quantization_cancelled"
    assert compress.requests == []


def test_estimate_is_about_a_quarter_of_the_source_for_four_bits(
    tmp_path: Path,
) -> None:
    plugins = plugins_for(tmp_path, FakeCompress())
    four = plugins["autoround-w4a16-awq"].estimate(AWQ)
    eight = plugins["autoround-w8a16-gptq"].estimate(GPTQ8)
    assert four.size_bytes == 1000 and eight.size_bytes == 2000
    assert four.seconds == plugins["autoround-w4a16-awq"].metadata.typical_seconds


def test_verify_given_wrong_or_missing_content_returns_false(tmp_path: Path) -> None:
    plugin = plugins_for(tmp_path, FakeCompress())["autoround-w4a16-awq"]
    out = run(plugin, AWQ)
    assert plugin.verify(out)
    other_bits = plugins_for(tmp_path, FakeCompress())["autoround-w8a16-gptq"]
    assert not other_bits.verify(out)  # 4 bits on disk, 8 expected
    (out / "model.safetensors").unlink()
    assert not plugin.verify(out)
    (out / "config.json").write_text("{not json")
    assert not plugin.verify(out)
    assert not plugin.verify(tmp_path / "missing")


def test_execute_given_a_cancel_during_compress_keeps_no_folder(
    tmp_path: Path,
) -> None:
    job = FakeJob()

    class CancelsDuringCompress(FakeCompress):
        def __call__(self, request: CompressRequest) -> None:
            super().__call__(request)
            job.cancel = True  # the user cancelled while AutoRound was running

    plugin = plugins_for(tmp_path, CancelsDuringCompress())["autoround-w4a16-awq"]
    with pytest.raises(DomainError) as error:
        run(plugin, AWQ, job)
    assert error.value.code == "quantization_cancelled"
    assert list((tmp_path / "artifacts").iterdir()) == []  # no final, no staging


def test_execute_given_a_valid_folder_appearing_meanwhile_keeps_it(
    tmp_path: Path,
) -> None:
    class OtherJobFinishesFirst(FakeCompress):
        def __call__(self, request: CompressRequest) -> None:
            super().__call__(request)
            # staging is "<name>.<job>.partial"; the folder to register is "<name>"
            name = request.output.name.removesuffix(".partial").rsplit(".", 1)[0]
            final = request.output.with_name(name)
            FakeCompress()(
                CompressRequest(request.source, request.dataset, final, request.variant)
            )
            (final / "registered.txt").write_text("registered by the other job")

    plugin = plugins_for(tmp_path, OtherJobFinishesFirst())["autoround-w4a16-awq"]
    out = run(plugin, AWQ)
    assert (out / "registered.txt").exists()  # the registered folder was not replaced
    assert [p.name for p in (tmp_path / "artifacts").iterdir()] == [out.name]


@pytest.mark.parametrize(
    ("method", "recipe"),
    [
        ("autoround-w4a16-awq", AWQ),
        (
            "autoround-w4a16-gptq",
            AWQ.model_copy(update={"method": "autoround-w4a16-gptq", "format": "gptq"}),
        ),
        ("autoround-w8a16-gptq", GPTQ8),
    ],
)
def test_execute_given_each_variant_writes_a_verified_folder(
    tmp_path: Path, method: str, recipe: Recipe
) -> None:
    compress = FakeCompress()
    plugin = plugins_for(tmp_path, compress)[method]
    out = run(plugin, recipe)
    assert plugin.verify(out)
    assert compress.requests[0].variant.bits == (8 if "w8" in method else 4)


def test_verify_given_no_packed_qweight_tensor_is_false(tmp_path: Path) -> None:
    plugin = plugins_for(tmp_path, FakeCompress())["autoround-w4a16-awq"]
    out = run(plugin, AWQ)
    write_safetensors(out / "model.safetensors", "model.layers.0.q_proj.weight")
    assert not plugin.verify(out)


def test_verify_given_a_bad_safetensors_header_is_false(tmp_path: Path) -> None:
    plugin = plugins_for(tmp_path, FakeCompress())["autoround-w4a16-awq"]
    out = run(plugin, AWQ)
    (out / "model.safetensors").write_bytes(b"x")  # the old fake: no header at all
    assert not plugin.verify(out)


def test_verify_given_a_symlinked_shard_is_false(tmp_path: Path) -> None:
    plugin = plugins_for(tmp_path, FakeCompress())["autoround-w4a16-awq"]
    out = run(plugin, AWQ)
    real = tmp_path / "elsewhere.safetensors"
    (out / "model.safetensors").rename(real)
    try:
        (out / "model.safetensors").symlink_to(real)
    except OSError:
        pytest.skip("symlinks are not allowed on this machine")
    assert not plugin.verify(out)


def test_estimate_given_a_broken_symlinked_shard_ignores_it(tmp_path: Path) -> None:
    plugin = plugins_for(tmp_path, FakeCompress())["autoround-w4a16-awq"]
    source = tmp_path / "models" / "org" / "m"
    try:
        (source / "gone.safetensors").symlink_to(source / "missing")
    except OSError:
        pytest.skip("symlinks are not allowed on this machine")
    assert plugin.estimate(AWQ).size_bytes == 1000


def test_execute_given_two_jobs_never_runs_two_compress_at_once(
    tmp_path: Path,
) -> None:
    class CountsConcurrency(FakeCompress):
        def __init__(self) -> None:
            super().__init__()
            self.active = 0
            self.peak = 0
            self.guard = threading.Lock()

        def __call__(self, request: CompressRequest) -> None:
            with self.guard:
                self.active += 1
                self.peak = max(self.peak, self.active)
            time.sleep(0.2)
            with self.guard:
                self.active -= 1
            super().__call__(request)

    compress = CountsConcurrency()
    plugins = plugins_for(tmp_path, compress)
    start = threading.Barrier(2)
    errors: list[BaseException] = []

    def job(method: str, recipe: Recipe) -> None:
        start.wait()
        try:
            run(plugins[method], recipe)
        except BaseException as error:  # noqa: BLE001  # reported by the assert below
            errors.append(error)

    threads = [
        threading.Thread(target=job, args=("autoround-w4a16-awq", AWQ)),
        threading.Thread(target=job, args=("autoround-w8a16-gptq", GPTQ8)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(compress.requests) == 2 and compress.peak == 1


def test_execute_given_an_unexpected_error_logs_the_traceback_only(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    plugin = plugins_for(tmp_path, FakeCompress(fail=True))["autoround-w4a16-awq"]
    with caplog.at_level(logging.ERROR), pytest.raises(DomainError) as error:
        run(plugin, AWQ)
    assert "Traceback" in caplog.text and "/secret/path" in caplog.text
    assert "secret" not in error.value.message


def test_execute_given_a_changed_dataset_content_uses_a_new_folder(
    tmp_path: Path,
) -> None:
    plugin = plugins_for(tmp_path, FakeCompress())["autoround-w4a16-awq"]
    first = run(plugin, AWQ)
    (tmp_path / "wiki.txt").write_text("edited calibration text")
    second = run(plugin, AWQ)
    assert first != second and first.is_dir() and second.is_dir()


def test_execute_given_a_verified_final_reuses_it_without_compressing(
    tmp_path: Path,
) -> None:
    first = run(plugins_for(tmp_path, FakeCompress())["autoround-w4a16-awq"], AWQ)
    compress = FakeCompress()
    again = run(plugins_for(tmp_path, compress)["autoround-w4a16-awq"], AWQ)
    assert again == first and compress.requests == []


def test_execute_given_a_failure_leaves_the_existing_final_untouched(
    tmp_path: Path,
) -> None:
    first = run(plugins_for(tmp_path, FakeCompress())["autoround-w4a16-awq"], AWQ)
    (first / "config.json").write_text("{}")  # no longer verified: a rerun compresses
    (first / "registered.txt").write_text("in use")
    compress = FakeCompress(fail=True)
    with pytest.raises(DomainError):
        run(plugins_for(tmp_path, compress)["autoround-w4a16-awq"], AWQ)
    assert len(compress.requests) == 1
    assert (first / "registered.txt").read_text() == "in use"
    assert [p.name for p in (tmp_path / "artifacts").iterdir()] == [first.name]


@pytest.mark.parametrize("missing", ["auto_round", "torch"])
def test_build_given_a_missing_library_returns_no_plugins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    real = importlib.util.find_spec

    def find_spec(name: str, package: str | None = None) -> object:
        return None if name == missing else real(name, package)

    monkeypatch.setattr(importlib.util, "find_spec", find_spec)
    built = build_llmc_plugins(
        work_dir=tmp_path,
        resolve_source=lambda model_id: tmp_path,
        resolve_dataset=lambda name: tmp_path,
    )
    assert built == []


def test_execute_given_a_cancel_while_waiting_for_the_gpu_never_runs_compress(
    tmp_path: Path,
) -> None:
    inside = threading.Event()
    release = threading.Event()

    class Holds(FakeCompress):
        def __call__(self, request: CompressRequest) -> None:
            inside.set()
            release.wait(timeout=10)
            super().__call__(request)

    waiting = FakeCompress()
    holder = plugins_for(tmp_path, Holds())["autoround-w4a16-awq"]
    second = plugins_for(tmp_path, waiting)["autoround-w8a16-gptq"]
    cancelled = FakeJob()
    errors: list[DomainError] = []

    def first() -> None:
        run(holder, AWQ)

    def other() -> None:
        try:
            run(second, GPTQ8, cancelled)
        except DomainError as error:
            errors.append(error)

    t1 = threading.Thread(target=first)
    t1.start()
    assert inside.wait(timeout=10)
    t2 = threading.Thread(target=other)
    t2.start()
    cancelled.cancel = True  # cancelled while the GPU is taken by the first job
    release.set()
    t1.join(timeout=20)
    t2.join(timeout=20)
    assert [e.code for e in errors] == ["quantization_cancelled"]
    assert waiting.requests == []
