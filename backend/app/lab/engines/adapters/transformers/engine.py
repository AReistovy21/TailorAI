"""In-process greedy decoding with PyTorch + transformers, one token per event.

A manual loop over the KV cache (not `TextIteratorStreamer`): it gives the logits
of every step for the top-k logprobs, needs no thread, and stops as soon as the
generator is closed.
"""

from collections.abc import Generator
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from app.lab.engines.contract import GenerationRequest, TokenEvent, TokenLogprob


class TransformersError(Exception):
    pass


class TransformersEngine:
    def __init__(self, model_dir: Path | str, context: int) -> None:
        path = Path(model_dir)
        if not path.is_dir():
            raise TransformersError(f"model folder {path.name} not found")
        self._context = context
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        dtype: Any = "auto" if self._device.type == "cuda" else torch.float32
        try:
            self._tokenizer: Any = AutoTokenizer.from_pretrained(path)
            model: Any = AutoModelForCausalLM.from_pretrained(path, dtype=dtype)
        except Exception:
            raise TransformersError(f"cannot load model {path.name}") from None
        self._model: Any = model.to(self._device).eval()

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        if self._model is None:
            raise TransformersError("engine is closed")
        ids = self._tokenizer(request.prompt, return_tensors="pt").input_ids
        if ids.shape[1] > self._context:
            raise TransformersError(
                f"prompt has {ids.shape[1]} tokens, more than the context of "
                f"{self._context}"
            )
        next_input = ids.to(self._device)
        cache: Any = None
        length = ids.shape[1]
        for _ in range(request.max_tokens):
            if length >= self._context:
                return
            token_id, logprobs, cache = self._step(
                next_input, cache, request.top_logprobs
            )
            if token_id == self._tokenizer.eos_token_id:
                return
            yield TokenEvent(self._decode(token_id), logprobs)
            next_input = torch.tensor([[token_id]], device=self._device)
            length += 1

    # no_grad on the step, not around the generator: grad mode is thread state and
    # must not stay switched off while the generator is suspended.
    @torch.no_grad()
    def _step(
        self, input_ids: torch.Tensor, cache: Any, top_k: int
    ) -> tuple[int, tuple[TokenLogprob, ...], Any]:
        try:
            output = self._model(input_ids, cache=cache, use_cache=True)
            logits = output.logits[0, -1].float()
        except Exception:
            raise TransformersError("decoding failed") from None
        token_id = int(torch.argmax(logits))
        if top_k <= 0:
            return token_id, (), output.cache
        top = torch.topk(torch.log_softmax(logits, dim=-1), min(top_k, logits.numel()))
        logprobs = tuple(
            TokenLogprob(self._decode(int(index)), float(value))
            for value, index in zip(top.values, top.indices, strict=True)
        )
        return token_id, logprobs, output.cache

    def _decode(self, token_id: int) -> str:
        text: str = self._tokenizer.decode([token_id])
        return text

    def close(self) -> None:
        if self._model is None:
            return
        self._model = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
