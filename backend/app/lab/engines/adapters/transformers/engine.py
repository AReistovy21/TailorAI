"""In-process greedy decoding with PyTorch + transformers, one token per event.

A manual loop over the KV cache (not `TextIteratorStreamer`): it gives the logits
of every step for the top-k logprobs, needs no thread, and stops as soon as the
generator is closed.
"""

from collections.abc import Generator
from pathlib import Path
from typing import Protocol

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from app.lab.engines.contract import GenerationRequest, TokenEvent, TokenLogprob


class TransformersError(Exception):
    pass


class _Encoding(Protocol):
    input_ids: torch.Tensor


class _Tokenizer(Protocol):
    @property
    def eos_token_id(self) -> int | None: ...

    @property
    def chat_template(self) -> str | dict[str, str] | None: ...

    def __call__(
        self, text: str, *, return_tensors: str, add_special_tokens: bool = True
    ) -> _Encoding: ...

    def apply_chat_template(
        self,
        conversation: list[dict[str, str]],
        *,
        tokenize: bool,
        add_generation_prompt: bool,
    ) -> object: ...

    def decode(self, token_ids: list[int]) -> str | list[str]: ...


class _Output(Protocol):
    logits: torch.Tensor
    cache: object


class _Model(Protocol):
    def __call__(
        self, input_ids: torch.Tensor, *, cache: object, use_cache: bool
    ) -> _Output: ...


def _decode(tokenizer: _Tokenizer, token_ids: list[int]) -> str:
    text = tokenizer.decode(token_ids)
    if not isinstance(text, str):
        raise TransformersError("tokenizer returned a batch for one sequence")
    return text


class TextStream:
    """Turns generated token ids into text pieces by decoding the whole answer.

    Decoding one token at a time drops SentencePiece spaces and splits multi-byte
    characters into U+FFFD; the text is held back while it ends in U+FFFD.
    """

    def __init__(self, tokenizer: _Tokenizer) -> None:
        self._tokenizer = tokenizer
        self._ids: list[int] = []
        self._sent = 0

    def push(self, token_id: int) -> str:
        self._ids.append(token_id)
        text = _decode(self._tokenizer, self._ids)
        return "" if text.endswith("�") else self._take(text)

    def flush(self) -> str:
        return self._take(_decode(self._tokenizer, self._ids))

    # shortcut: assumes the decoded prefix never changes; true for byte-level BPE
    # and SentencePiece, recheck if a tokenizer rewrites earlier text on decode.
    def _take(self, text: str) -> str:
        piece = text[self._sent :]
        self._sent = len(text)
        return piece


class TransformersEngine:
    def __init__(self, model_dir: Path | str, context: int) -> None:
        path = Path(model_dir)
        if not path.is_dir():
            raise TransformersError(f"model folder {path.name} not found")
        self._context = context
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        dtype: str | torch.dtype = (
            "auto" if self._device.type == "cuda" else torch.float32
        )
        try:
            self._tokenizer: _Tokenizer = AutoTokenizer.from_pretrained(path)
            loaded: object = AutoModelForCausalLM.from_pretrained(path, dtype=dtype)
        except Exception:
            raise TransformersError(f"cannot load model {path.name}") from None
        if not isinstance(loaded, torch.nn.Module):
            raise TransformersError(f"model {path.name} is not a PyTorch model")
        self._model: _Model | None = loaded.to(self._device).eval()

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        if self._model is None:
            raise TransformersError("engine is closed")
        if request.temperature:
            raise TransformersError(
                "this engine decodes greedily: temperature must be 0"
            )
        ids = self._input_ids(request)
        if ids.shape[1] > self._context:
            raise TransformersError(
                f"prompt has {ids.shape[1]} tokens, more than the context of "
                f"{self._context}"
            )
        next_input = ids.to(self._device)
        cache: object = None
        length = ids.shape[1]
        text = TextStream(self._tokenizer)
        for _ in range(request.max_tokens):
            if length >= self._context:
                break
            token_id, logprobs, cache = self._step(
                self._model, next_input, cache, request.top_logprobs
            )
            if token_id == self._tokenizer.eos_token_id:
                break
            yield TokenEvent(text.push(token_id), logprobs)
            next_input = torch.tensor([[token_id]], device=self._device)
            length += 1
        # only text that is still invalid UTF-8 at the end is left: one extra event
        held = text.flush()
        if held:
            yield TokenEvent(held)

    def _input_ids(self, request: GenerationRequest) -> torch.Tensor:
        """Through the tokenizer's chat template when asked and it has one."""
        if request.system_prompt and not self._tokenizer.chat_template:
            raise TransformersError("no chat template to send the system prompt with")
        if not (request.chat and self._tokenizer.chat_template):
            return self._tokenizer(request.prompt, return_tensors="pt").input_ids
        try:
            text = self._tokenizer.apply_chat_template(
                request.messages(), tokenize=False, add_generation_prompt=True
            )
        except Exception:
            raise TransformersError("the chat template could not be applied") from None
        if not isinstance(text, str):
            raise TransformersError("the chat template did not return text")
        # the template already writes the special tokens (BOS) it wants
        encoded = self._tokenizer(text, return_tensors="pt", add_special_tokens=False)
        return encoded.input_ids

    # no_grad on the step, not around the generator: grad mode is thread state and
    # must not stay switched off while the generator is suspended.
    @torch.no_grad()
    def _step(
        self, model: _Model, input_ids: torch.Tensor, cache: object, top_k: int
    ) -> tuple[int, tuple[TokenLogprob, ...], object]:
        try:
            output = model(input_ids, cache=cache, use_cache=True)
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
        return _decode(self._tokenizer, [token_id])

    def close(self) -> None:
        if self._model is None:
            return
        self._model = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
