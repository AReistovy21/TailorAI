"""Next-token logits of a GGUF file, through `llama-server` (llama.cpp).

`llama-server` gives no logits of the prompt positions, but `/completion` with the
prompt as token ids, `n_predict: 1` and `n_probs` = the vocabulary size returns the
float32 log-softmax of the raw logits of the last prompt position over every token
(`post_sampling_probs` off: before any sampler). So row i is one request on the first
i + 1 tokens; the prompt cache makes each request evaluate only the new token. A
log-softmax row is the logits up to a constant, which the KL, Top-1 and perplexity
ignore. Decision and measurements: docs/steps/P3.2d.md.

No `dtype` attribute: the weights' storage type (f16, q8_0) is what a compare
measures, so the dtype check of `compare` must not block it.
"""

import http.client
import json
import os
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from app.core.errors import DomainError
from app.lab.engines.adapters.llama_cpp import BINARY_ENV
from app.lab.engines.process import ProcessTree, free_port, pump
from app.lab.evaluation.reference.tokenizer import tokenizer_hash
from app.lab.evaluation.sources.gguf_header import read_tokens

HOST = "127.0.0.1"
STARTUP_TIMEOUT_S = 120.0
REQUEST_TIMEOUT_S = 300.0  # one position of a large model on CPU, full vocabulary


def _failed(why: str) -> DomainError:
    return DomainError("engine_failed", f"llama-server {why}.")


def _discard(line: str) -> None:
    return


class GgufLogitsSource:
    """A `LogitsSource` on the GGUF at `gguf_path`, run by a private `llama-server`.

    `binary` is the `llama-server` executable; `None` reads env `LLAMA_SERVER_PATH`.
    Call `close()` to stop the server.
    """

    def __init__(self, gguf_path: Path, binary: Path | None = None) -> None:
        tokens = read_tokens(gguf_path)
        self._vocab_size = len(tokens)
        self._tokenizer_hash = tokenizer_hash({t: i for i, t in enumerate(tokens)})
        server = binary or Path(os.environ.get(BINARY_ENV) or "")
        if not server.name or not server.is_file():
            raise DomainError(
                "engine_unavailable",
                f"llama-server is not installed: set {BINARY_ENV} to its executable.",
            )
        self._port = free_port(HOST)
        argv = [
            str(server),
            *("--model", str(gguf_path)),
            *("--host", HOST, "--port", str(self._port)),
            *("--parallel", "1"),  # one slot, so every request reuses its cache
        ]
        try:
            self._tree: ProcessTree | None = ProcessTree(argv)
        except OSError as exc:
            raise DomainError(
                "engine_unavailable", "llama-server cannot be started."
            ) from exc
        assert self._tree.process.stdout is not None  # set by stdout=PIPE
        threading.Thread(  # an unread pipe fills up and freezes the server
            target=pump, args=(self._tree.process.stdout, _discard), daemon=True
        ).start()
        try:
            self._wait_healthy()
        except BaseException:
            self.close()
            raise

    @property
    def tokenizer_hash(self) -> str:
        return self._tokenizer_hash

    def logits(self, token_ids: list[int]) -> npt.NDArray[np.float32]:
        if self._tree is None:
            raise DomainError("source_closed", "The server of this source is closed.")
        rows = np.empty((len(token_ids), self._vocab_size), dtype=np.float32)
        try:
            for i in range(len(token_ids)):
                rows[i] = self._next_logprobs(token_ids[: i + 1])
        except BaseException:
            self.close()  # a server that answered badly is not trusted again
            raise
        return rows

    def close(self) -> None:
        if self._tree is None:
            return
        tree, self._tree = self._tree, None
        tree.stop()

    def _wait_healthy(self) -> None:
        assert self._tree is not None
        deadline = time.monotonic() + STARTUP_TIMEOUT_S
        while time.monotonic() < deadline:
            if self._tree.process.poll() is not None:
                raise DomainError(
                    "source_invalid", "llama-server could not load the GGUF file."
                )
            if self._get_status("/health") == http.client.OK:
                return
            time.sleep(0.1)
        raise _failed(f"was not ready after {STARTUP_TIMEOUT_S:g} s")

    def _get_status(self, path: str) -> int | None:
        conn = http.client.HTTPConnection(HOST, self._port, timeout=1.0)
        try:
            conn.request("GET", path)
            return conn.getresponse().status
        except (OSError, http.client.HTTPException):
            return None  # not listening yet, or still loading the model
        finally:
            conn.close()

    def _next_logprobs(self, prompt: list[int]) -> npt.NDArray[np.float32]:
        body = {
            "prompt": prompt,
            "n_predict": 1,
            "n_probs": self._vocab_size,
            "post_sampling_probs": False,
            "cache_prompt": True,
        }
        answer = self._post("/completion", body)
        try:
            top = answer["completion_probabilities"][0]["top_logprobs"]
            pairs = [(int(item["id"]), float(item["logprob"])) for item in top]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise _failed("answered without token probabilities") from exc
        ids = [token for token, _ in pairs]
        if sorted(ids) != list(range(self._vocab_size)):
            raise _failed("did not return the probability of every token")
        row = np.empty(self._vocab_size, dtype=np.float32)
        row[ids] = [logprob for _, logprob in pairs]
        return row

    def _post(self, path: str, body: dict[str, object]) -> Any:
        conn = http.client.HTTPConnection(HOST, self._port, timeout=REQUEST_TIMEOUT_S)
        try:
            conn.request(
                "POST", path, json.dumps(body), {"Content-Type": "application/json"}
            )
            response = conn.getresponse()
            data = response.read()
        except (OSError, http.client.HTTPException) as exc:
            raise _failed("did not answer") from exc
        finally:
            conn.close()
        if response.status != http.client.OK:
            raise _failed(f"answered with status {response.status}")
        try:
            return json.loads(data)
        except ValueError as exc:
            raise _failed("answered with invalid JSON") from exc
