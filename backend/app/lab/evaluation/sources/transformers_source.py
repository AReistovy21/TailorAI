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


class _Tokenizer(Protocol):
    bos_token_id: int | None
    eos_token_id: int | None

    def get_vocab(self) -> dict[str, int]: ...

    def encode(self, text: str, add_special_tokens: bool) -> list[int]: ...


_DEFAULT_MAX_LENGTH = 2048  # lm-eval's default when the config names no window
_WINDOW_ATTRS = ("n_positions", "max_position_embeddings", "n_ctx")


class TransformersLogitsSource:
    """A `LogitsSource` on the model in `folder`, run on `device` ("cpu", "cuda")."""

    def __init__(self, folder: Path, device: str) -> None:
        self._device = torch.device(device)
        self._tokenizer: _Tokenizer = AutoTokenizer.from_pretrained(
            folder, local_files_only=True, trust_remote_code=False
        )
        self._tokenizer_hash = tokenizer_hash(self._tokenizer.get_vocab())
        loaded: object = AutoModelForCausalLM.from_pretrained(
            folder, dtype="auto", local_files_only=True, trust_remote_code=False
        )
        if not isinstance(loaded, torch.nn.Module):
            raise DomainError("source_invalid", "The folder is not a PyTorch model.")
        config = loaded.config
        windows = (getattr(config, name, None) for name in _WINDOW_ATTRS)
        self._max_length = next(
            (w for w in windows if isinstance(w, int)), _DEFAULT_MAX_LENGTH
        )
        self._model: _Model | None = loaded.to(self._device).eval()

    @property
    def tokenizer_hash(self) -> str:
        return self._tokenizer_hash

    @property
    def max_length(self) -> int:
        return self._max_length

    @property
    def start_token_id(self) -> int | None:
        """BOS, else EOS: the token lm-eval puts before an empty context."""
        bos = self._tokenizer.bos_token_id
        return bos if bos is not None else self._tokenizer.eos_token_id

    def encode(self, text: str) -> list[int]:
        return self._tokenizer.encode(text, add_special_tokens=False)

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
