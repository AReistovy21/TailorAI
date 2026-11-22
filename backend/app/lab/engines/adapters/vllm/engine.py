"""vLLM adapter: runs `vllm serve` as a subprocess and streams `/v1/completions`."""

import http.client
import threading
import time
from collections.abc import Callable, Generator, Sequence
from pathlib import Path

from app.lab.engines.adapters.openai_compatible.engine import (
    OpenAICompatibleEngine,
    OpenAICompatibleError,
)
from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.engines.process import STOP_GRACE_S, ProcessTree, free_port, pump

HOST = "127.0.0.1"
HEALTH_TIMEOUT_S = 1.0


class VLLMError(Exception):
    """vllm serve could not start, answered badly or is gone."""


def _no_log(line: str) -> None:
    return


class VLLMEngine:
    def __init__(
        self,
        model_path: Path | str,
        context: int,
        *,
        command: Sequence[str],
        log: Callable[[str], None] = _no_log,
        startup_timeout_s: float = 600.0,
    ) -> None:
        path = Path(model_path)
        if not path.exists():
            raise VLLMError(f"model not found: {path.name}")
        self._port = free_port(HOST)
        argv = [
            *command,
            *("serve", str(path)),
            *("--host", HOST, "--port", str(self._port)),
            *("--max-model-len", str(context)),
        ]
        self._closed = False
        # vLLM serves the model under the name it was given on the command line.
        self._client = OpenAICompatibleEngine(
            f"http://{HOST}:{self._port}/v1", str(path)
        )
        self._tree = ProcessTree(argv)
        assert self._tree.process.stdout is not None  # set by stdout=PIPE
        self._reader = threading.Thread(
            target=pump, args=(self._tree.process.stdout, log), daemon=True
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
            code = self._tree.process.poll()
            if code is not None:
                raise VLLMError(f"vllm serve exited with code {code}")
            if self._health_ok():
                return
            time.sleep(0.2)
        raise VLLMError(f"vllm serve not healthy after {timeout_s:g} s")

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
            raise VLLMError("engine is closed")
        try:
            yield from self._client.stream(request)
        except OpenAICompatibleError as error:
            raise VLLMError(f"vllm stream failed: {error}") from error

    def close(self) -> None:
        self._closed = True
        self._client.close()
        self._tree.stop()  # also when the server died: its children may live on
        self._reader.join(STOP_GRACE_S)
