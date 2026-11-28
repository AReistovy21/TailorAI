"""A tiny synthetic safetensors model folder for the FP8 plugin tests."""

import json
import uuid
from pathlib import Path

import torch
from safetensors.torch import save_file

LINEAR = "model.layers.0.mlp.up_proj.weight"
NORM = "model.layers.0.input_layernorm.weight"
EMBED = "model.embed_tokens.weight"
BIAS = "model.layers.0.mlp.up_proj.bias"
HEAD = "lm_head.weight"
LINEAR_2 = "model.layers.1.mlp.down_proj.weight"


class FakeJob:
    def __init__(self, cancel_after: int | None = None) -> None:
        self.lines: list[str] = []
        self.job_id = uuid.uuid4()
        self.machine_id = uuid.uuid4()
        self.polls = 0
        self.cancel_after = cancel_after

    def log(self, line: str) -> None:
        self.lines.append(line)

    def set_progress(self, percent: int, message: str | None = None) -> None:
        pass

    def is_cancelled(self) -> bool:
        self.polls += 1
        return self.cancel_after is not None and self.polls > self.cancel_after


def make_model(folder: Path, seed: int = 0) -> dict[str, torch.Tensor]:
    """Two shards, an index, a config and a tokenizer; returns every tensor."""
    gen = torch.Generator().manual_seed(seed)
    shard_1 = {
        LINEAR: torch.randn(16, 8, generator=gen, dtype=torch.float32).bfloat16(),
        NORM: torch.ones(8, dtype=torch.bfloat16),
        EMBED: torch.randn(32, 8, generator=gen).bfloat16(),
        BIAS: torch.randn(16, generator=gen).bfloat16(),
    }
    shard_2 = {
        HEAD: torch.randn(32, 8, generator=gen).bfloat16(),
        LINEAR_2: torch.randn(8, 16, generator=gen).bfloat16(),
    }
    folder.mkdir(parents=True, exist_ok=True)
    names = ("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors")
    save_file(shard_1, str(folder / names[0]), metadata={"format": "pt"})
    save_file(shard_2, str(folder / names[1]), metadata={"format": "pt"})
    weight_map = {k: names[0] for k in shard_1} | {k: names[1] for k in shard_2}
    index = {"metadata": {"total_size": 1}, "weight_map": weight_map}
    (folder / "model.safetensors.index.json").write_text(json.dumps(index))
    (folder / "config.json").write_text(json.dumps({"model_type": "llama"}))
    (folder / "tokenizer.json").write_text('{"version": "1.0"}')
    (folder / "README.md").write_text("not copied")
    return shard_1 | shard_2
