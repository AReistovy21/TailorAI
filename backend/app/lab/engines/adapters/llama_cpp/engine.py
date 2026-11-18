"""llama.cpp adapter: runs `llama-server` as a subprocess and streams `/completion`."""

import http.client
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Generator, Sequence
from pathlib import Path
from typing import IO

from app.lab.engines.contract import GenerationRequest, TokenEvent, TokenLogprob

HOST = "127.0.0.1"
HEALTH_TIMEOUT_S = 1.0
# Seconds without a byte before a stream is declared dead (long prompts are slow).
READ_TIMEOUT_S = 300.0
STOP_GRACE_S = 5.0


class LlamaCppError(Exception):
    """llama-server could not start, answered badly or is gone."""


def _no_log(line: str) -> None:
    return


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind((HOST, 0))
        port: int = probe.getsockname()[1]
        return port


def _pump(stream: IO[str], log: Callable[[str], None]) -> None:
    for line in stream:
        log(line.rstrip("\r\n"))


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
        self._port = _free_port()
        argv = [
            *command,
            *("--model", str(path), "--ctx-size", str(context)),
            *("--host", HOST, "--port", str(self._port)),
        ]
        self._closed = False
        self._process = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            start_new_session=True,  # own process group, so close() reaches children
        )
        assert self._process.stdout is not None  # set by stdout=PIPE
        self._reader = threading.Thread(
            target=_pump, args=(self._process.stdout, log), daemon=True
        )
        self._reader.start()
        try:
            self._wait_healthy(startup_timeout_s)
        except BaseException:
            self.close()
            raise

    def _wait_healthy(self, timeout_s: float) -> None:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            code = self._process.poll()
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

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        if self._closed:
            raise LlamaCppError("engine is closed")
        body: dict[str, object] = {
            "prompt": request.prompt,
            "n_predict": request.max_tokens,
            "stream": True,
        }
        if request.top_logprobs > 0:
            body["n_probs"] = request.top_logprobs
        conn = http.client.HTTPConnection(HOST, self._port, timeout=READ_TIMEOUT_S)
        try:
            yield from self._completion(conn, body)
        except (OSError, http.client.HTTPException, ValueError) as error:
            raise LlamaCppError(f"llama-server stream failed: {error}") from error
        finally:
            conn.close()  # closing the generator lands here: drops the request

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
        if self._process.poll() is None:
            _stop_tree(self._process)
        self._reader.join(STOP_GRACE_S)


def _stop_tree(process: subprocess.Popen[str]) -> None:
    """Stop the server and its children: a wrapper script must not leave orphans."""
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(STOP_GRACE_S)
    except subprocess.TimeoutExpired:
        if sys.platform != "win32":
            os.killpg(process.pid, signal.SIGKILL)
        process.kill()
        process.wait()
