"""Next-token logits of a downloaded Transformers folder (safetensors)."""

import json
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt
import torch
from safetensors.torch import load_file
from transformers import (
    AutoConfig,
    AutoModelForCausalLM,
    AutoRoundConfig,
    AutoTokenizer,
)

from app.core.errors import DomainError
from app.lab.evaluation.reference.tokenizer import tokenizer_hash
from app.lab.evaluation.sources.fp8 import (
    check_supported,
    dequantize_fp8_state,
    is_fp8_config,
    is_gptq_config,
)
from app.lab.evaluation.sources.policy import (
    check_bytes_fit,
    check_fits,
    count_parameters,
    count_safetensors_bytes,
    default_dtype,
    pick_device,
)
from app.lab.quantization.gpu import release_gpu_memory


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
    """A `LogitsSource` on the model in `folder`, run on `device` in `dtype`.

    `device=None` picks the GPU when there is one; `dtype=None` is the default of the
    device (`policy.default_dtype`). The model is loaded straight on the device.
    `adapter` is a LoRA folder put on top of the model with peft, never merged.
    """

    def __init__(
        self,
        folder: Path,
        device: str | None = None,
        dtype: str | None = None,
        adapter: Path | None = None,
    ) -> None:
        device = device or pick_device(torch.cuda.is_available())
        self.dtype = dtype or default_dtype(device)
        self._device = torch.device(device)
        config = _read_config(folder)
        check_supported(config)
        if self._device.type == "cuda":
            free, _total = torch.cuda.mem_get_info(self._device)
            if is_gptq_config(config):
                check_bytes_fit(count_safetensors_bytes(folder), free)
            else:
                check_fits(count_parameters(folder), self.dtype, free)
        self._tokenizer: _Tokenizer = AutoTokenizer.from_pretrained(
            folder, local_files_only=True, trust_remote_code=False
        )
        self._tokenizer_hash = tokenizer_hash(self._tokenizer.get_vocab())
        torch_dtype = getattr(torch, self.dtype)
        if is_fp8_config(config):
            with self._device:  # built and filled straight on the device
                loaded = _load_fp8(folder, self._device, torch_dtype)
        elif is_gptq_config(config):
            loaded = _load_gptq(folder, self._device, torch_dtype)
        else:
            # shortcut: transformers 5 refuses a torch.device context (and device_map)
            # around from_pretrained without `accelerate`, so a plain folder still
            # passes through CPU RAM; load it on the device once accelerate is allowed
            loaded = AutoModelForCausalLM.from_pretrained(
                folder,
                dtype=torch_dtype,
                local_files_only=True,
                trust_remote_code=False,
            )
        if not isinstance(loaded, torch.nn.Module):
            raise DomainError("source_invalid", "The folder is not a PyTorch model.")
        if adapter is not None:
            loaded = _with_adapter(loaded, adapter)
        loaded = loaded.to(self._device)
        windows = (getattr(loaded.config, name, None) for name in _WINDOW_ATTRS)
        self._max_length = next(
            (w for w in windows if isinstance(w, int)), _DEFAULT_MAX_LENGTH
        )
        self._model: _Model | None = loaded.eval()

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
        release_gpu_memory()


def _read_config(folder: Path) -> dict[str, Any]:
    try:
        config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DomainError(
            "source_invalid", "The model has no valid config.json."
        ) from exc
    if not isinstance(config, dict):
        raise DomainError("source_invalid", "config.json is not a JSON object.")
    return config


def _with_adapter(model: torch.nn.Module, adapter: Path) -> torch.nn.Module:
    """The LoRA of `adapter` on top of `model`: safetensors only, read from disk."""
    try:  # peft is the optional train extra
        from peft import LoraConfig, PeftModel
    except ImportError:
        raise DomainError(
            "train_extra_missing", "The optional train extra (peft) is not installed."
        ) from None
    files = (adapter / "adapter_config.json", adapter / "adapter_model.safetensors")
    if any(f.is_symlink() or f.is_junction() for f in files):
        raise DomainError("artifact_unsafe", "A file of the adapter is a link.")
    try:
        config = json.loads(files[0].read_text(encoding="utf-8"))
    except (OSError, ValueError):
        config = None
    # no .bin weights: peft would unpickle them
    if (
        not isinstance(config, dict)
        or config.get("peft_type") != "LORA"
        or not files[1].is_file()
    ):
        raise DomainError(
            "adapter_invalid", "The adapter is not a LoRA adapter in safetensors."
        )
    # an existing folder: peft reads it and never asks the Hub
    lora = LoraConfig.from_pretrained(str(adapter))
    return PeftModel.from_pretrained(model, str(adapter), config=lora)


def _load_gptq(folder: Path, device: torch.device, dtype: torch.dtype) -> object:
    """A GPTQ folder through auto_round's kernels, straight on `device`.

    transformers' own GPTQ loader needs gptqmodel, which does not install on Windows;
    `AutoRoundConfig` makes transformers hand the folder to auto_round instead
    (`check_supported` has made sure auto_round, and with it accelerate, is there).
    """
    return AutoModelForCausalLM.from_pretrained(
        folder,
        quantization_config=AutoRoundConfig(backend="auto"),
        device_map=str(device),
        dtype=dtype,
        local_files_only=True,
        trust_remote_code=False,
    )


def _load_fp8(folder: Path, device: torch.device, dtype: torch.dtype) -> object:
    """Build the plain architecture and load the FP8 shards dequantized (see `fp8`)."""
    config = AutoConfig.from_pretrained(
        folder, local_files_only=True, trust_remote_code=False
    )
    del config.quantization_config  # else transformers wants its own FP8 loader
    model = AutoModelForCausalLM.from_config(  # type: ignore[no-untyped-call]  # untyped in transformers
        config, dtype=dtype, trust_remote_code=False
    )
    state: dict[str, torch.Tensor] = {}
    for shard in sorted(folder.glob("*.safetensors")):
        state |= load_file(shard, device=str(device))
    result = model.load_state_dict(dequantize_fp8_state(state), strict=False)
    model.tie_weights()
    loaded = {t.data_ptr() for k, t in model.state_dict().items() if k in state}
    tensors = model.state_dict()
    missing = [k for k in result.missing_keys if tensors[k].data_ptr() not in loaded]
    if missing:
        raise DomainError(
            "source_invalid", f"The FP8 folder misses {len(missing)} weights."
        )
    return model
