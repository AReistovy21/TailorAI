"""LoRA / QLoRA training adapter behind a small Protocol (lazy ML imports)."""

from __future__ import annotations

import gc
import importlib
import importlib.util
import json
import random
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from app.core.errors import ConflictError, DomainError

type TrainMethod = Literal["qlora", "lora16"]

_BASE_PACKAGES: tuple[str, ...] = ("torch", "transformers", "peft", "trl")


class TrainContext(Protocol):
    """What a trainer needs from a job context."""

    def log(self, line: str) -> None: ...

    def set_progress(self, percent: int, message: str | None = None) -> None: ...

    def is_cancelled(self) -> bool: ...


@dataclass(frozen=True)
class TrainSpec:
    """Everything a trainer needs to run one LoRA / QLoRA fine-tuning job."""

    model_dir: Path
    dataset_path: Path
    output_dir: Path
    method: TrainMethod
    rank: int
    alpha: int
    learning_rate: float
    epochs: int
    batch_size: int
    max_seq_length: int
    max_steps: int | None
    seed: int


@dataclass(frozen=True)
class TrainOutcome:
    """Summary returned when training finishes."""

    steps: int
    final_loss: float | None


class Trainer(Protocol):
    """Runs LoRA / QLoRA training and saves only the adapter in `spec.output_dir`."""

    def check_dependencies(self, method: str) -> None: ...

    def train(self, spec: TrainSpec, ctx: TrainContext) -> TrainOutcome: ...


def check_dependencies(method: str) -> None:
    """Refuse training before queuing if required optional packages are missing."""
    required = list(_BASE_PACKAGES)
    if method == "qlora":
        required.append("bitsandbytes")
    missing = [pkg for pkg in required if importlib.util.find_spec(pkg) is None]
    if missing:
        names = ", ".join(missing)
        raise ConflictError(
            "training_dependency_missing",
            f"Training requires optional packages not installed: {names}.",
        )


class _TrainingControl(Protocol):
    should_training_stop: bool


class TrainingProgressHandler:
    """Translates trainer callbacks into JSON job logs, progress, and cancel stops."""

    def __init__(self, ctx: TrainContext) -> None:
        self._ctx = ctx
        self.steps = 0
        self.final_loss: float | None = None

    def on_log(self, state: object, logs: Mapping[str, object] | None) -> None:
        if not logs or "loss" not in logs:
            return
        raw_loss = logs["loss"]
        if not isinstance(raw_loss, int | float):
            return
        raw_lr = logs.get("learning_rate", 0.0)
        lr = float(raw_lr) if isinstance(raw_lr, int | float) else 0.0
        step = int(getattr(state, "global_step", 0))
        total = int(getattr(state, "max_steps", 0))
        loss = float(raw_loss)
        self.steps = step
        self.final_loss = loss
        self._ctx.log(
            json.dumps(
                {
                    "step": step,
                    "totalSteps": total,
                    "loss": loss,
                    "learningRate": lr,
                }
            )
        )
        if total > 0:
            percent = min(99, step * 100 // total)
            self._ctx.set_progress(percent, f"Step {step}/{total}")

    def on_step_end(self, state: object, control: _TrainingControl) -> None:
        if self._ctx.is_cancelled():
            control.should_training_stop = True


def _format_row(row: dict[str, object], tokenizer: object) -> str:
    """Turn one validated instruction or chat JSONL row into plain training text."""
    if "messages" in row:
        messages = row["messages"]
        apply_chat = getattr(tokenizer, "apply_chat_template", None)
        has_template = bool(getattr(tokenizer, "chat_template", None))
        if callable(apply_chat) and has_template:
            rendered = apply_chat(messages, tokenize=False)
            if isinstance(rendered, str):
                return rendered
        if isinstance(messages, list):
            parts = [
                f"{m['role']}: {m['content']}" for m in messages if isinstance(m, dict)
            ]
            return "\n".join(parts)
    prompt = str(row.get("prompt", ""))
    completion = str(row.get("completion", ""))
    return f"{prompt}\n{completion}"


def _load_texts(dataset_path: Path, tokenizer: object) -> list[dict[str, str]]:
    """Read a validated JSONL dataset safely (JSON only, never eval/exec)."""
    records: list[dict[str, str]] = []
    with dataset_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            row: object = json.loads(line)
            if not isinstance(row, dict):
                raise DomainError("dataset_invalid", "Dataset row must be an object.")
            records.append({"text": _format_row(row, tokenizer)})
    return records


class PeftTrainer:
    """Real LoRA / QLoRA trainer backed by PyTorch, Transformers, PEFT, and TRL."""

    def check_dependencies(self, method: str) -> None:
        check_dependencies(method)

    def train(self, spec: TrainSpec, ctx: TrainContext) -> TrainOutcome:
        self.check_dependencies(spec.method)

        import torch
        from transformers import (
            AutoModelForCausalLM,
            AutoTokenizer,
            BitsAndBytesConfig,
            TrainerCallback,
            set_seed,
        )

        # Loaded via import_module so mypy passes with or without optional extras.
        datasets_mod = importlib.import_module("datasets")
        peft_mod = importlib.import_module("peft")
        trl_mod = importlib.import_module("trl")
        dataset_cls = datasets_mod.Dataset
        lora_config_cls = peft_mod.LoraConfig
        sft_config_cls = trl_mod.SFTConfig
        sft_trainer_cls = trl_mod.SFTTrainer

        random.seed(spec.seed)
        set_seed(spec.seed)
        torch.manual_seed(spec.seed)
        has_cuda = torch.cuda.is_available()
        if has_cuda:
            torch.cuda.manual_seed_all(spec.seed)

        tokenizer = AutoTokenizer.from_pretrained(
            str(spec.model_dir),
            local_files_only=True,
            trust_remote_code=False,
        )
        if getattr(tokenizer, "pad_token", None) is None:
            eos = getattr(tokenizer, "eos_token", None)
            if eos is not None:
                tokenizer.pad_token = eos

        records = _load_texts(spec.dataset_path, tokenizer)
        train_dataset = dataset_cls.from_list(records)

        use_bf16 = has_cuda and torch.cuda.is_bf16_supported()
        use_fp16 = has_cuda and not use_bf16
        compute_dtype = (
            torch.bfloat16
            if use_bf16
            else (torch.float16 if use_fp16 else torch.float32)
        )

        model_kwargs: dict[str, object] = {
            "local_files_only": True,
            "trust_remote_code": False,
        }
        if spec.method == "qlora":
            model_kwargs["quantization_config"] = BitsAndBytesConfig(  # type: ignore[no-untyped-call]  # untyped in transformers stub
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=compute_dtype,
                bnb_4bit_use_double_quant=True,
            )
            if has_cuda:
                model_kwargs["device_map"] = "auto"
        else:
            model_kwargs["dtype"] = compute_dtype

        model = AutoModelForCausalLM.from_pretrained(
            str(spec.model_dir), **model_kwargs
        )
        progress = TrainingProgressHandler(ctx)

        class _Callback(TrainerCallback):
            def on_log(
                self,
                args: object,
                state: object,
                control: object,
                logs: dict[str, object] | None = None,
                **kwargs: object,
            ) -> None:
                progress.on_log(state, logs)

            def on_step_end(
                self,
                args: object,
                state: object,
                control: _TrainingControl,
                **kwargs: object,
            ) -> None:
                progress.on_step_end(state, control)

        peft_config = lora_config_cls(
            r=spec.rank,
            lora_alpha=spec.alpha,
            target_modules="all-linear",
            task_type="CAUSAL_LM",
            bias="none",
        )

        spec.output_dir.mkdir(parents=True, exist_ok=True)
        sft_config = sft_config_cls(
            output_dir=str(spec.output_dir),
            num_train_epochs=spec.epochs,
            max_steps=spec.max_steps if spec.max_steps is not None else -1,
            per_device_train_batch_size=spec.batch_size,
            learning_rate=spec.learning_rate,
            logging_steps=1,
            logging_strategy="steps",
            save_strategy="no",
            report_to=[],
            seed=spec.seed,
            data_seed=spec.seed,
            max_length=spec.max_seq_length,
            dataset_text_field="text",
            bf16=use_bf16,
            fp16=use_fp16,
            use_cpu=not has_cuda,
            dataloader_pin_memory=has_cuda,
        )

        trainer = sft_trainer_cls(
            model=model,
            args=sft_config,
            train_dataset=train_dataset,
            processing_class=tokenizer,
            peft_config=peft_config,
            callbacks=[_Callback()],
        )
        try:
            trainer.train()
            if not ctx.is_cancelled():
                save_pretrained = getattr(trainer.model, "save_pretrained", None)
                if callable(save_pretrained):
                    save_pretrained(str(spec.output_dir))
        finally:
            del trainer
            del model
            gc.collect()
            if has_cuda:
                torch.cuda.empty_cache()

        return TrainOutcome(steps=progress.steps, final_loss=progress.final_loss)
