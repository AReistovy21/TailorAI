"""Transformers adapter: runs a local model folder and feeds block hooks to the sum."""

import gc
import inspect
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import numpy as np

from app.core.errors import ConflictError, DomainError
from app.core.jobs.runner import JobContext
from app.lab.hardware.probe import ram_available_bytes
from app.lab.quantization.layers.contribution import (
    AnalysisResult,
    ContributionAccumulator,
    FloatArray,
)

_WINDOW_CAP = 512
_WEIGHT_SUFFIXES = frozenset({".safetensors", ".bin", ".pt", ".pth"})

if TYPE_CHECKING:
    import torch


class HiddenStateSource(Protocol):
    """Runs a model folder on calibration text and returns per-block contributions."""

    def ensure_fits(self, model_dir: Path) -> None: ...

    def collect(
        self,
        model_dir: Path,
        calibration_text: str,
        max_tokens: int,
        job: JobContext,
    ) -> AnalysisResult: ...


def weights_size_bytes(model_dir: Path) -> int:
    """Total size of the weight files at the top of a model folder."""
    return sum(
        path.stat().st_size
        for path in model_dir.iterdir()
        if path.suffix in _WEIGHT_SUFFIXES and path.is_file()
    )


def free_memory_bytes(device: str) -> int:
    """Free memory of the device the model will be loaded on."""
    if device == "cuda":
        import torch

        # torch reports the device it will actually use (CUDA_VISIBLE_DEVICES aware)
        return int(torch.cuda.mem_get_info()[0])
    return ram_available_bytes()


def find_decoder_blocks(model: object) -> Sequence[object]:
    """The decoder's `layers` ModuleList, or 409 `analysis_unsupported`."""
    from torch import nn

    candidates: list[object] = []
    get_decoder = getattr(model, "get_decoder", None)
    if callable(get_decoder):
        try:
            candidates.append(getattr(get_decoder(), "layers", None))
        except (AttributeError, ValueError, NotImplementedError):
            pass  # transformers raises for models without a decoder lookup rule
    candidates.append(getattr(getattr(model, "model", None), "layers", None))
    for layers in candidates:
        if isinstance(layers, nn.ModuleList) and len(layers) > 0:
            return list(layers)
    raise ConflictError("analysis_unsupported", "No decoder blocks found.")


def _to_numpy(tensor: object) -> FloatArray:
    import torch

    assert isinstance(tensor, torch.Tensor)
    return np.asarray(tensor.detach().to(torch.float64).cpu().numpy())


def _block_hook(
    acc: ContributionAccumulator, block: int
) -> Callable[[object, tuple[object, ...], dict[str, object], object], None]:
    """Hook reading the block's own input and first output, never the final norm."""

    def hook(
        module: object,
        args: tuple[object, ...],
        kwargs: dict[str, object],
        output: object,
    ) -> None:
        inputs = args[0] if args else kwargs["hidden_states"]
        outputs = output[0] if isinstance(output, tuple | list) else output
        acc.add(block, _to_numpy(inputs), _to_numpy(outputs))

    return hook


class TransformersHiddenStateSource:
    """Loads a local transformers folder and measures each decoder block."""

    def __init__(self, free_memory: Callable[[str], int] = free_memory_bytes) -> None:
        self._free_memory = free_memory

    def ensure_fits(self, model_dir: Path) -> None:
        try:
            import torch
        except ImportError:
            return  # the job reports transformers_unavailable
        device = "cuda" if torch.cuda.is_available() else "cpu"
        needed = weights_size_bytes(model_dir)
        if needed > self._free_memory(device):
            raise ConflictError(
                "analysis_out_of_memory",
                f"The model weights do not fit the free memory of the {device}.",
            )

    def collect(
        self,
        model_dir: Path,
        calibration_text: str,
        max_tokens: int,
        job: JobContext,
    ) -> AnalysisResult:
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError:
            raise DomainError(
                "transformers_unavailable",
                "PyTorch and transformers are required for layer analysis.",
            ) from None

        self.ensure_fits(model_dir)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        job.log(f"Loading tokenizer and model on {device}")
        tokenizer = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True)
        model = AutoModelForCausalLM.from_pretrained(
            str(model_dir), local_files_only=True, dtype="auto"
        )
        try:
            model.requires_grad_(False)
            model.eval()  # type: ignore[no-untyped-call]  # untyped in transformers stub
            model.to(device)  # type: ignore[arg-type]  # stub expects a torch.device
            encoded = tokenizer(
                calibration_text, return_tensors="pt", add_special_tokens=False
            )
            return _run(model, encoded["input_ids"], max_tokens, device, job)
        finally:
            del model
            gc.collect()
            if device == "cuda":
                torch.cuda.empty_cache()


def _run(
    model: "torch.nn.Module",
    encoded_ids: "torch.Tensor",
    max_tokens: int,
    device: str,
    job: JobContext,
) -> AnalysisResult:
    """Forward the tokens window by window with one hook per decoder block."""
    import torch

    input_ids = encoded_ids[0] if encoded_ids.ndim == 2 else encoded_ids
    input_ids = input_ids[:max_tokens]
    total_tokens = int(input_ids.numel())
    if total_tokens == 0:
        raise DomainError(
            "calibration_empty", "The calibration set produced zero tokens."
        )

    config = getattr(model, "config", None)
    max_pos = int(getattr(config, "max_position_embeddings", _WINDOW_CAP))
    window = max(1, min(max_pos, _WINDOW_CAP))
    top_k = int(getattr(config, "num_experts_per_tok", 1) or 1)
    extra: dict[str, object] = {}
    if "output_router_logits" in inspect.signature(model.forward).parameters:
        extra["output_router_logits"] = True

    blocks = find_decoder_blocks(model)
    acc = ContributionAccumulator(blocks=len(blocks), top_k=top_k)
    handles = [
        block.register_forward_hook(_block_hook(acc, index), with_kwargs=True)
        for index, block in enumerate(blocks)
        if isinstance(block, torch.nn.Module)
    ]
    offsets = range(0, total_tokens, window)
    try:
        with torch.inference_mode():
            for step, start in enumerate(offsets, start=1):
                if job.is_cancelled():
                    raise DomainError("job_cancelled", "The job was cancelled.")
                chunk = input_ids[start : start + window].unsqueeze(0).to(device)
                outputs = model(input_ids=chunk, use_cache=False, **extra)
                router = getattr(outputs, "router_logits", None)
                if router is not None:
                    acc.add_router_logits(
                        [None if r is None else _to_numpy(r) for r in router]
                    )
                done = min(start + window, total_tokens)
                job.set_progress(
                    int(step * 90 / len(offsets)),
                    f"Processed {done}/{total_tokens} tokens",
                )
    finally:
        for handle in handles:
            handle.remove()

    try:
        layers = acc.result()
    except ValueError:
        raise DomainError(
            "analysis_failed", "The decoder blocks did not run on the tokens."
        ) from None
    return AnalysisResult(tokens=total_tokens, layers=layers)
