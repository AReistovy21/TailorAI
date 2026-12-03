"""llama.cpp adapter: runs `llama-server` as a subprocess and streams `/completion`.

A chat request is first turned into a prompt by `/apply-template`, which uses the
chat template stored in the GGUF; a build without that endpoint gets the raw prompt,
unless the request has a system prompt (then it fails).
"""

import http.client
import json
import threading
import time
from collections.abc import Callable, Generator, Sequence
from pathlib import Path

from app.lab.engines.contract import GenerationRequest, TokenEvent, TokenLogprob
from app.lab.engines.process import STOP_GRACE_S, ProcessTree, free_port, pump

HOST = "127.0.0.1"
HEALTH_TIMEOUT_S = 1.0
# Seconds without a byte before a stream is declared dead (long prompts are slow).
READ_TIMEOUT_S = 300.0
TEMPLATE_TIMEOUT_S = 30.0


class LlamaCppError(Exception):
    """llama-server could not start, answered badly or is gone."""


def _no_log(line: str) -> None:
    return


def _malformed() -> LlamaCppError:
    return LlamaCppError("malformed llama-server chunk")


def _as_dict(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise _malformed()
    return value


def _as_list(value: object) -> list[object]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise _malformed()
    return value


def _as_str(value: object) -> str:
    if not isinstance(value, str):
        raise _malformed()
    return value


def _as_float(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise _malformed()
    return float(value)


def _event(chunk: dict[str, object]) -> TokenEvent:
    logprobs = tuple(
        TokenLogprob(_as_str(top.get("token")), _as_float(top.get("logprob")))
        for position in _as_list(chunk.get("completion_probabilities"))
        for top in map(_as_dict, _as_list(_as_dict(position).get("top_logprobs")))
    )
    return TokenEvent(_as_str(chunk.get("content", "")), logprobs)


class LlamaCppEngine:
    def __init__(
        self,
        model_path: Path | str,
        context: int,
        *,
        command: Sequence[str],
        log: Callable[[str], None] = _no_log,
        startup_timeout_s: float = 60.0,
    ) -> None:
        path = Path(model_path)
        if not path.is_file():
            raise LlamaCppError(f"model file not found: {path.name}")
        self._port = free_port(HOST)
        argv = [
            *command,
            *("--model", str(path), "--ctx-size", str(context)),
            *("--host", HOST, "--port", str(self._port)),
        ]
        self._closed = False
        self._tree = ProcessTree(argv)
        assert self._tree.process.stdout is not None  # set by stdout=PIPE
        self._reader = threading.Thread(
            target=pump, args=(self._tree.process.stdout, log), daemon=True
        )
        self._reader.start()
        try:
            self._wait_healthy(startup_timeout_s)
            # Streams llama-server decodes at once (`--parallel`, auto by default).
            self.max_concurrency = self._total_slots()
        except BaseException:
            self.close()
            raise

    def _wait_healthy(self, timeout_s: float) -> None:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            code = self._tree.process.poll()
            if code is not None:
                raise LlamaCppError(f"llama-server exited with code {code}")
            if self._health_ok():
                return
            time.sleep(0.1)
        raise LlamaCppError(f"llama-server not healthy after {timeout_s:g} s")

    def _health_ok(self) -> bool:
        conn = http.client.HTTPConnection(HOST, self._port, timeout=HEALTH_TIMEOUT_S)
        try:
            conn.request("GET", "/health")
            return conn.getresponse().status == 200
        except (OSError, http.client.HTTPException):
            return False  # not listening yet, or still loading the model
        finally:
            conn.close()

    def _total_slots(self) -> int:
        """`total_slots` of `GET /props`; 1 when the build does not tell."""
        conn = http.client.HTTPConnection(HOST, self._port, timeout=TEMPLATE_TIMEOUT_S)
        try:
            conn.request("GET", "/props")
            response = conn.getresponse()
            if response.status != http.client.OK:
                return 1
            slots = json.load(response).get("total_slots")
        except (OSError, http.client.HTTPException, ValueError, AttributeError):
            return 1
        finally:
            conn.close()
        return slots if type(slots) is int and slots > 0 else 1

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        if self._closed:
            raise LlamaCppError("engine is closed")
        prompt = self._chat_prompt(request.messages()) if request.chat else None
        if prompt is None and request.system_prompt is not None:
            # the raw prompt would drop the system turn: a different test
            raise LlamaCppError("no chat template to send the system prompt with")
        body: dict[str, object] = {
            "prompt": request.prompt if prompt is None else prompt,
            "n_predict": request.max_tokens,
            "stream": True,
        }
        if request.top_logprobs > 0:
            body["n_probs"] = request.top_logprobs
        if request.temperature is not None:
            body["temperature"] = request.temperature
        if request.grammar is not None:
            body["grammar"] = request.grammar
        conn = http.client.HTTPConnection(HOST, self._port, timeout=READ_TIMEOUT_S)
        try:
            yield from self._completion(conn, body)
        except (OSError, http.client.HTTPException, ValueError) as error:
            raise LlamaCppError(f"llama-server stream failed: {error}") from error
        finally:
            conn.close()  # closing the generator lands here: drops the request

    def _chat_prompt(self, messages: list[dict[str, str]]) -> str | None:
        """The prompt rendered by the model's chat template, None when unavailable."""
        conn = http.client.HTTPConnection(HOST, self._port, timeout=TEMPLATE_TIMEOUT_S)
        try:
            conn.request(
                "POST",
                "/apply-template",
                body=json.dumps({"messages": messages}),
                headers={"Content-Type": "application/json"},
            )
            response = conn.getresponse()
            if response.status != http.client.OK:
                return None
            prompt = json.load(response).get("prompt")
        except (OSError, http.client.HTTPException, ValueError, AttributeError):
            return None
        finally:
            conn.close()
        return prompt if isinstance(prompt, str) and prompt else None

    def _completion(
        self, conn: http.client.HTTPConnection, body: dict[str, object]
    ) -> Generator[TokenEvent, None, None]:
        conn.request(
            "POST",
            "/completion",
            body=json.dumps(body),
            headers={"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise LlamaCppError(f"llama-server answered {response.status}")
        for raw in response:
            line = raw.decode("utf-8").strip()
            if not line.startswith("data:"):
                continue
            chunk = _as_dict(json.loads(line.removeprefix("data:")))
            if "error" in chunk:
                raise LlamaCppError(f"llama-server error: {chunk['error']}")
            event = _event(chunk)
            if event.text or event.logprobs:
                yield event
            if chunk.get("stop"):
                return
        raise LlamaCppError("llama-server stream ended before the stop chunk")

    def close(self) -> None:
        self._closed = True
        self._tree.stop()  # also when the server died: its children may live on
        self._reader.join(STOP_GRACE_S)
