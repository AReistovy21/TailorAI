"""Next-token logits of a downloaded Transformers folder (safetensors)."""

from pathlib import Path
from typing import Protocol

import numpy as np
import numpy.typing as npt
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from app.core.errors import DomainError
from app.lab.evaluation.reference.tokenizer import tokenizer_hash


class _Output(Protocol):
    logits: torch.Tensor


class _Model(Protocol):
    def __call__(self, input_ids: torch.Tensor) -> _Output: ...


class TransformersLogitsSource:
    """A `LogitsSource` on the model in `folder`, run on `device` ("cpu", "cuda")."""

    def __init__(self, folder: Path, device: str) -> None:
        self._device = torch.device(device)
        vocab: dict[str, int] = AutoTokenizer.from_pretrained(
            folder, local_files_only=True, trust_remote_code=False
        ).get_vocab()
        self._tokenizer_hash = tokenizer_hash(vocab)
        loaded: object = AutoModelForCausalLM.from_pretrained(
            folder, dtype="auto", local_files_only=True, trust_remote_code=False
        )
        if not isinstance(loaded, torch.nn.Module):
            raise DomainError("source_invalid", "The folder is not a PyTorch model.")
        self._model: _Model | None = loaded.to(self._device).eval()

    @property
    def tokenizer_hash(self) -> str:
        return self._tokenizer_hash

    def logits(self, token_ids: list[int]) -> npt.NDArray[np.float32]:
        if self._model is None:
            raise DomainError("source_closed", "The model of this source is closed.")
        ids = torch.tensor([token_ids], device=self._device)
        with torch.inference_mode():
            out = self._model(ids).logits[0]
        return np.asarray(out.float().cpu().numpy(), dtype=np.float32)

    def close(self) -> None:
        if self._model is None:
            return
        self._model = None
        # shortcut: inline because release_gpu_memory() (quantization/gpu.py) is not
        # on this branch yet; switch to it once the P2.7 fix branch is merged
        if self._device.type == "cuda":
            torch.cuda.empty_cache()
