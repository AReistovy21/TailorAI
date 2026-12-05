"""P6.3: PeftTrainer unit tests and CPU real-path test (skipped without peft/trl)."""

import gc
import hashlib
import importlib.util
import json
import math
from dataclasses import dataclass
from pathlib import Path

import pytest

from app.core.errors import ConflictError
from app.lab.training.trainer import (
    PeftTrainer,
    TrainingProgressHandler,
    TrainOutcome,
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


def _build_tiny_llama(model_dir: Path, *, chat_template: str | None = None) -> Path:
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
        "user": 12,
        "assistant": 13,
        "system": 14,
        ":": 15,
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
    if chat_template is not None:
        fast_tok.chat_template = chat_template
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
    torch = pytest.importorskip("torch")
    pytest.importorskip("transformers")
    peft = pytest.importorskip("peft")
    pytest.importorskip("trl")
    st_torch = pytest.importorskip("safetensors.torch")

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

    def run_once(
        out_name: str, seed: int
    ) -> tuple[TrainOutcome, list[dict[str, object]], Path]:
        out_dir = tmp_path / out_name
        ctx = _StubContext()
        spec = TrainSpec(
            base_model="org/name",
            model_dir=model_dir,
            dataset_path=dataset_path,
            output_dir=out_dir,
            method="lora16",
            rank=4,
            alpha=8,
            learning_rate=0.05,
            epochs=1,
            batch_size=2,
            max_seq_length=32,
            max_steps=6,
            seed=seed,
        )
        outcome = trainer.train(spec, ctx)
        assert outcome.steps == 6
        assert outcome.final_loss is not None
        parsed = [json.loads(line) for line in ctx.logs]
        return outcome, parsed, out_dir

    outcome_a, logs_a, out_a = run_once("adapter_a", seed=42)
    _outcome_b, logs_b, out_b = run_once("adapter_b", seed=42)
    _outcome_c, logs_c, out_c = run_once("adapter_c", seed=99)

    # Item 3: adapter_config.json uses org/name, no README.md, no host path anywhere
    cfg_path = out_a / "adapter_config.json"
    assert cfg_path.is_file()
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert cfg["base_model_name_or_path"] == "org/name"
    assert not (out_a / "README.md").exists()

    forbidden_paths = {
        variant
        for p in (tmp_path, model_dir)
        for variant in (str(p), p.as_posix(), json.dumps(str(p))[1:-1])
    }
    for file_path in out_a.rglob("*"):
        if file_path.is_file():
            text = file_path.read_bytes().decode("utf-8", errors="ignore")
            for forbidden in forbidden_paths:
                assert forbidden not in text, (
                    f"Absolute path {forbidden!r} leaked into {file_path.name}"
                )

    weights_a_path = out_a / "adapter_model.safetensors"
    weights_b_path = out_b / "adapter_model.safetensors"
    weights_c_path = out_c / "adapter_model.safetensors"
    assert weights_a_path.is_file()
    assert weights_b_path.is_file()

    # Item 3: deterministic SHA-256 on CPU with same seed
    sha_a = hashlib.sha256(weights_a_path.read_bytes()).hexdigest()
    sha_b = hashlib.sha256(weights_b_path.read_bytes()).hexdigest()
    assert sha_a == sha_b

    # Item 5: prove training happened (non-zero lora_B, seed effect, loss drops)
    tensors_a = st_torch.load_file(str(weights_a_path))
    tensors_b = st_torch.load_file(str(weights_b_path))
    tensors_c = st_torch.load_file(str(weights_c_path))

    lora_b_keys = [k for k in tensors_a if "lora_B" in k]
    assert lora_b_keys
    assert any(float(tensors_a[k].abs().max().item()) > 0.0 for k in lora_b_keys)

    lora_a_keys = [k for k in tensors_a if "lora_A" in k]
    assert lora_a_keys
    assert all(torch.equal(tensors_a[k], tensors_b[k]) for k in lora_a_keys)
    assert any(not torch.equal(tensors_a[k], tensors_c[k]) for k in lora_a_keys)

    losses_a = [float(entry["loss"]) for entry in logs_a]  # type: ignore[arg-type]
    losses_b = [float(entry["loss"]) for entry in logs_b]  # type: ignore[arg-type]
    losses_c = [float(entry["loss"]) for entry in logs_c]  # type: ignore[arg-type]

    assert len(logs_a) == 6
    assert [entry["step"] for entry in logs_a] == [1, 2, 3, 4, 5, 6]
    assert all(math.isfinite(loss) for loss in losses_a)
    assert outcome_a.final_loss == pytest.approx(losses_a[-1])
    assert losses_a[-1] < losses_a[0]
    assert losses_a == pytest.approx(losses_b, abs=1e-6)
    assert losses_a != pytest.approx(losses_c, abs=1e-4)

    base = transformers.AutoModelForCausalLM.from_pretrained(
        str(model_dir), local_files_only=True
    )
    loaded = peft.PeftModel.from_pretrained(base, str(out_a))
    assert loaded is not None


def test_peft_trainer_cancels_after_model_load_and_after_trainer_build(
    tmp_path: Path,
) -> None:
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    pytest.importorskip("peft")
    pytest.importorskip("trl")

    model_dir = _build_tiny_llama(tmp_path / "tiny_llama")
    dataset_path = tmp_path / "train.jsonl"
    dataset_path.write_text(
        json.dumps({"prompt": "question one", "completion": "answer hello"}) + "\n",
        encoding="utf-8",
    )
    trainer = PeftTrainer()

    # Check #1: cancel right after model load (before SFTTrainer is built)
    out_1 = tmp_path / "cancel_after_load"
    ctx_1 = _StubContext(cancel_after=1)
    spec_1 = TrainSpec(
        base_model="org/name",
        model_dir=model_dir,
        dataset_path=dataset_path,
        output_dir=out_1,
        method="lora16",
        rank=4,
        alpha=8,
        learning_rate=0.01,
        epochs=1,
        batch_size=1,
        max_seq_length=32,
        max_steps=2,
        seed=42,
    )
    outcome_1 = trainer.train(spec_1, ctx_1)
    assert outcome_1 == TrainOutcome(steps=0, final_loss=None)
    assert ctx_1.logs == []
    assert not (out_1 / "adapter_config.json").exists()

    # Check #2: cancel right after SFTTrainer is built (before trainer.train())
    out_2 = tmp_path / "cancel_after_build"
    ctx_2 = _StubContext(cancel_after=2)
    spec_2 = TrainSpec(
        base_model="org/name",
        model_dir=model_dir,
        dataset_path=dataset_path,
        output_dir=out_2,
        method="lora16",
        rank=4,
        alpha=8,
        learning_rate=0.01,
        epochs=1,
        batch_size=1,
        max_seq_length=32,
        max_steps=2,
        seed=42,
    )
    outcome_2 = trainer.train(spec_2, ctx_2)
    assert outcome_2 == TrainOutcome(steps=0, final_loss=None)
    assert ctx_2.logs == []
    assert not (out_2 / "adapter_config.json").exists()


def test_peft_trainer_frees_memory_when_model_load_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("torch")
    transformers = pytest.importorskip("transformers")
    pytest.importorskip("peft")
    pytest.importorskip("trl")

    model_dir = _build_tiny_llama(tmp_path / "tiny_llama")
    dataset_path = tmp_path / "train.jsonl"
    dataset_path.write_text(
        json.dumps({"prompt": "question one", "completion": "answer hello"}) + "\n",
        encoding="utf-8",
    )

    def boom(*args: object, **kwargs: object) -> object:
        raise RuntimeError("simulated_load_failure")

    gc_calls = 0
    real_gc = gc.collect

    def spy_gc() -> int:
        nonlocal gc_calls
        gc_calls += 1
        return real_gc()

    monkeypatch.setattr(transformers.AutoModelForCausalLM, "from_pretrained", boom)
    monkeypatch.setattr(gc, "collect", spy_gc)

    spec = TrainSpec(
        base_model="org/name",
        model_dir=model_dir,
        dataset_path=dataset_path,
        output_dir=tmp_path / "out_fail",
        method="lora16",
        rank=4,
        alpha=8,
        learning_rate=0.01,
        epochs=1,
        batch_size=1,
        max_seq_length=32,
        max_steps=2,
        seed=42,
    )
    with pytest.raises(RuntimeError, match="simulated_load_failure"):
        PeftTrainer().train(spec, _StubContext())
    assert gc_calls >= 1


def test_peft_trainer_given_chat_dataset_without_and_with_template(
    tmp_path: Path,
) -> None:
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    pytest.importorskip("peft")
    pytest.importorskip("trl")

    chat_rows = [
        {
            "messages": [
                {"role": "system", "content": "answer question"},
                {"role": "user", "content": "question one"},
                {"role": "assistant", "content": "answer hello world"},
            ]
        },
        {
            "messages": [
                {"role": "user", "content": "question two"},
                {"role": "assistant", "content": "answer world hello"},
            ]
        },
        {
            "messages": [
                {"role": "user", "content": "question three"},
                {"role": "assistant", "content": "answer one two"},
            ]
        },
        {
            "messages": [
                {"role": "user", "content": "question four"},
                {"role": "assistant", "content": "answer three four"},
            ]
        },
    ]
    dataset_path = tmp_path / "chat.jsonl"
    dataset_path.write_text(
        "".join(json.dumps(r) + "\n" for r in chat_rows), encoding="utf-8"
    )
    trainer = PeftTrainer()

    # 1) Tokenizer WITHOUT chat_template -> fallback to prompt/completion
    no_tpl_dir = _build_tiny_llama(tmp_path / "tiny_no_tpl", chat_template=None)
    out_no_tpl = tmp_path / "out_no_tpl"
    ctx_no_tpl = _StubContext()
    outcome_no_tpl = trainer.train(
        TrainSpec(
            base_model="org/chat",
            model_dir=no_tpl_dir,
            dataset_path=dataset_path,
            output_dir=out_no_tpl,
            method="lora16",
            rank=4,
            alpha=8,
            learning_rate=0.01,
            epochs=1,
            batch_size=2,
            max_seq_length=32,
            max_steps=2,
            seed=42,
        ),
        ctx_no_tpl,
    )
    assert outcome_no_tpl.steps == 2
    assert outcome_no_tpl.final_loss is not None
    assert math.isfinite(outcome_no_tpl.final_loss)
    assert (out_no_tpl / "adapter_config.json").is_file()

    # 2) Tokenizer WITH chat_template -> native messages passed to TRL
    tiny_template = (
        "{% for message in messages %}"
        "{{ message['role'] }}: {{ message['content'] }}\n"
        "{% endfor %}"
    )
    with_tpl_dir = _build_tiny_llama(
        tmp_path / "tiny_with_tpl", chat_template=tiny_template
    )
    out_with_tpl = tmp_path / "out_with_tpl"
    ctx_with_tpl = _StubContext()
    outcome_with_tpl = trainer.train(
        TrainSpec(
            base_model="org/chat",
            model_dir=with_tpl_dir,
            dataset_path=dataset_path,
            output_dir=out_with_tpl,
            method="lora16",
            rank=4,
            alpha=8,
            learning_rate=0.01,
            epochs=1,
            batch_size=2,
            max_seq_length=32,
            max_steps=2,
            seed=42,
        ),
        ctx_with_tpl,
    )
    assert outcome_with_tpl.steps == 2
    assert outcome_with_tpl.final_loss is not None
    assert math.isfinite(outcome_with_tpl.final_loss)
    assert (out_with_tpl / "adapter_config.json").is_file()


def test_trl_masks_prompt_tokens_in_completion_only_loss(tmp_path: Path) -> None:
    pytest.importorskip("torch")
    transformers = pytest.importorskip("transformers")
    peft = pytest.importorskip("peft")
    trl = pytest.importorskip("trl")
    datasets_mod = pytest.importorskip("datasets")

    from app.lab.training.trainer import _load_records

    model_dir = _build_tiny_llama(tmp_path / "tiny_llama")
    tokenizer = transformers.AutoTokenizer.from_pretrained(
        str(model_dir), local_files_only=True, trust_remote_code=False
    )
    dataset_path = tmp_path / "inst.jsonl"
    dataset_path.write_text(
        json.dumps({"prompt": "question one two\n", "completion": "answer hello world"})
        + "\n",
        encoding="utf-8",
    )

    records = _load_records(dataset_path, tokenizer)
    assert list(records[0].keys()) == ["prompt", "completion"]
    ds = datasets_mod.Dataset.from_list(records)

    model = transformers.AutoModelForCausalLM.from_pretrained(
        str(model_dir), local_files_only=True
    )
    sft_config = trl.SFTConfig(
        output_dir=str(tmp_path / "sft_out"),
        max_length=32,
        use_cpu=True,
        report_to=[],
    )
    sft_trainer = trl.SFTTrainer(
        model=model,
        args=sft_config,
        train_dataset=ds,
        processing_class=tokenizer,
        peft_config=peft.LoraConfig(
            r=4, lora_alpha=8, target_modules="all-linear", task_type="CAUSAL_LM"
        ),
    )

    example = sft_trainer.train_dataset[0]
    batch = sft_trainer.data_collator([example])
    labels: list[int] = batch["labels"][0].tolist()
    prompt_len = len(tokenizer.encode("question one two", add_special_tokens=False))
    assert prompt_len >= 3
    # Prompt tokens are masked with -100; completion tokens are unmasked (>= 0).
    assert all(tok == -100 for tok in labels[:prompt_len])
    assert any(tok >= 0 for tok in labels[prompt_len:])
