"""P6.3: PeftTrainer unit tests and CPU real-path test (skipped without peft/trl)."""

import importlib.util
import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from app.core.errors import ConflictError
from app.lab.training.trainer import (
    PeftTrainer,
    TrainingProgressHandler,
    TrainSpec,
    check_dependencies,
)


class _StubContext:
    def __init__(self, *, cancel_after: int | None = None) -> None:
        self.logs: list[str] = []
        self.progress: list[tuple[int, str | None]] = []
        self.cancel_after = cancel_after
        self._checks = 0

    def log(self, line: str) -> None:
        self.logs.append(line)

    def set_progress(self, percent: int, message: str | None = None) -> None:
        self.progress.append((percent, message))

    def is_cancelled(self) -> bool:
        self._checks += 1
        return self.cancel_after is not None and self._checks >= self.cancel_after


@dataclass
class _StubState:
    global_step: int
    max_steps: int


@dataclass
class _StubControl:
    should_training_stop: bool = False


def test_check_dependencies_given_missing_package_raises_409(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_find_spec = importlib.util.find_spec

    def fake_find_spec(name: str, package: str | None = None) -> object:
        if name == "peft":
            return None
        return real_find_spec(name, package) if name == "builtins" else object()

    monkeypatch.setattr(importlib.util, "find_spec", fake_find_spec)
    with pytest.raises(ConflictError) as error:
        check_dependencies("lora16")
    assert error.value.code == "training_dependency_missing"
    assert "peft" in error.value.message


def test_check_dependencies_given_qlora_requires_bitsandbytes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_find_spec(name: str, package: str | None = None) -> object:
        return None if name == "bitsandbytes" else object()

    monkeypatch.setattr(importlib.util, "find_spec", fake_find_spec)
    # lora16 does not require bitsandbytes
    check_dependencies("lora16")
    with pytest.raises(ConflictError) as error:
        check_dependencies("qlora")
    assert error.value.code == "training_dependency_missing"
    assert "bitsandbytes" in error.value.message


def test_training_progress_handler_logs_json_and_stops_on_cancel() -> None:
    ctx = _StubContext(cancel_after=2)
    handler = TrainingProgressHandler(ctx)
    state = _StubState(global_step=2, max_steps=4)
    control = _StubControl()

    handler.on_log(state, {"loss": 1.25, "learning_rate": 0.0002})
    assert len(ctx.logs) == 1
    assert json.loads(ctx.logs[0]) == {
        "step": 2,
        "totalSteps": 4,
        "loss": 1.25,
        "learningRate": 0.0002,
    }
    assert handler.steps == 2
    assert handler.final_loss == pytest.approx(1.25)
    assert ctx.progress[-1][0] == 50

    handler.on_step_end(state, control)
    assert control.should_training_stop is False
    handler.on_step_end(state, control)
    assert control.should_training_stop is True


def _build_tiny_llama(model_dir: Path) -> Path:
    import torch
    import transformers
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace

    vocab = {
        "<unk>": 0,
        "<pad>": 1,
        "<s>": 2,
        "</s>": 3,
        "hello": 4,
        "world": 5,
        "answer": 6,
        "question": 7,
        "one": 8,
        "two": 9,
        "three": 10,
        "four": 11,
    }
    tok = Tokenizer(WordLevel(vocab=vocab, unk_token="<unk>"))
    tok.pre_tokenizer = Whitespace()
    fast_tok = transformers.PreTrainedTokenizerFast(  # type: ignore[no-untyped-call]
        tokenizer_object=tok,
        unk_token="<unk>",
        pad_token="<pad>",
        bos_token="<s>",
        eos_token="</s>",
    )
    model_dir.mkdir(parents=True, exist_ok=True)
    fast_tok.save_pretrained(str(model_dir))
    torch.manual_seed(0)
    config = transformers.LlamaConfig(
        vocab_size=64,
        hidden_size=32,
        intermediate_size=64,
        num_hidden_layers=2,
        num_attention_heads=2,
        num_key_value_heads=2,
        max_position_embeddings=64,
        pad_token_id=1,
        bos_token_id=2,
        eos_token_id=3,
    )
    model = transformers.LlamaForCausalLM(config)
    model.save_pretrained(str(model_dir))
    return model_dir


def test_peft_trainer_given_tiny_llama_trains_lora16_and_reproduces_losses(
    tmp_path: Path,
) -> None:
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    peft = pytest.importorskip("peft")
    pytest.importorskip("trl")

    import transformers

    model_dir = _build_tiny_llama(tmp_path / "tiny_llama")
    dataset_path = tmp_path / "train.jsonl"
    rows = [
        {"prompt": "question one", "completion": "answer hello world"},
        {"prompt": "question two", "completion": "answer world hello"},
        {"prompt": "question three", "completion": "answer one two"},
        {"prompt": "question four", "completion": "answer three four"},
        {"prompt": "hello question", "completion": "world answer one"},
        {"prompt": "world question", "completion": "hello answer two"},
    ]
    dataset_path.write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )

    trainer = PeftTrainer()

    def run_once(out_name: str) -> tuple[list[dict[str, object]], Path]:
        out_dir = tmp_path / out_name
        ctx = _StubContext()
        spec = TrainSpec(
            model_dir=model_dir,
            dataset_path=dataset_path,
            output_dir=out_dir,
            method="lora16",
            rank=4,
            alpha=8,
            learning_rate=0.001,
            epochs=1,
            batch_size=2,
            max_seq_length=32,
            max_steps=3,
            seed=42,
        )
        outcome = trainer.train(spec, ctx)
        assert outcome.steps == 3
        assert outcome.final_loss is not None
        parsed = [json.loads(line) for line in ctx.logs]
        return parsed, out_dir

    logs_a, out_a = run_once("adapter_a")
    logs_b, _out_b = run_once("adapter_b")

    assert (out_a / "adapter_config.json").is_file()
    assert (out_a / "adapter_model.safetensors").is_file() or (
        out_a / "adapter_model.bin"
    ).is_file()
    assert len(logs_a) == 3
    assert [entry["step"] for entry in logs_a] == [1, 2, 3]
    assert all(isinstance(entry["loss"], float) for entry in logs_a)
    assert [entry["loss"] for entry in logs_a] == pytest.approx(
        [entry["loss"] for entry in logs_b], abs=1e-4
    )

    base = transformers.AutoModelForCausalLM.from_pretrained(
        str(model_dir), local_files_only=True
    )
    loaded = peft.PeftModel.from_pretrained(base, str(out_a))
    assert loaded is not None
