"""InferenceEngine over the streaming OpenAI API of a local server.

A chat request goes to /chat/completions, where the server applies the model's own
chat template; a raw one, or a chat one the server refuses, to /completions.
"""

import http.client
import json
import logging
import socket
from collections.abc import Generator
from dataclasses import dataclass
from urllib.parse import urlsplit

from app.lab.engines.adapters.openai_compatible.endpoint import validate_local_base_url
from app.lab.engines.contract import GenerationRequest, TokenEvent, TokenLogprob

_DONE = "[DONE]"
# 400: the model has no chat template (vLLM); 404: the server has no chat endpoint.
_CHAT_REFUSED = frozenset({400, 404})
MODELS_TIMEOUT_S = 10.0

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Timeouts:
    """Seconds; a silent server must not hang a job, a cold load must not fail it."""

    connect: float = 10.0
    # Until the first token: the server may still be loading the model from disk.
    first_token: float = 900.0
    # Between two chunks once tokens flow.
    idle: float = 60.0


class OpenAICompatibleError(Exception):
    """The local server could not be reached or answered something unusable."""


def _fail(reason: str) -> OpenAICompatibleError:
    # The reason never holds the URL, a path or the server's body.
    logger.warning("openai-compatible engine: %s", reason)
    return OpenAICompatibleError(reason)


def _as_dict(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError("expected a JSON object")
    return value


def _first(value: object) -> object:
    if not isinstance(value, list):
        raise TypeError("expected a JSON array")
    return value[0]


def _as_float(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError("expected a JSON number")
    return float(value)


def _with_temperature(
    body: dict[str, object], request: GenerationRequest
) -> dict[str, object]:
    if request.temperature is not None:
        body["temperature"] = request.temperature
    return body


def _ranked(pairs: list[tuple[str, float]], limit: int) -> tuple[TokenLogprob, ...]:
    pairs.sort(key=lambda item: item[1], reverse=True)
    return tuple(TokenLogprob(token, lp) for token, lp in pairs[:limit])


def _completion_event(choice: dict[str, object], limit: int) -> TokenEvent:
    logprobs: tuple[TokenLogprob, ...] = ()
    if limit > 0 and choice.get("logprobs"):
        top = _as_dict(_first(_as_dict(choice["logprobs"])["top_logprobs"]))
        logprobs = _ranked([(t, _as_float(lp)) for t, lp in top.items()], limit)
    return TokenEvent(str(choice["text"]), logprobs)


def _chat_event(choice: dict[str, object], limit: int) -> TokenEvent:
    content = _as_dict(choice.get("delta", {})).get("content")
    logprobs: tuple[TokenLogprob, ...] = ()
    if limit > 0 and choice.get("logprobs"):
        position = _as_dict(_first(_as_dict(choice["logprobs"])["content"]))
        tops = position["top_logprobs"]
        pairs = [
            (str(_as_dict(t)["token"]), _as_float(_as_dict(t)["logprob"]))
            for t in (tops if isinstance(tops, list) else [])
        ]
        logprobs = _ranked(pairs, limit)
    return TokenEvent(content if isinstance(content, str) else "", logprobs)


def _event(payload: str, limit: int, *, chat: bool) -> TokenEvent:
    try:
        choice = _as_dict(_first(_as_dict(json.loads(payload))["choices"]))
        return (_chat_event if chat else _completion_event)(choice, limit)
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise _fail("the server sent an unreadable chunk") from exc


@dataclass
class _Open:
    sock: socket.socket
    response: http.client.HTTPResponse

    def close(self) -> None:
        self.response.close()
        self.sock.close()


class _Server:
    """Where the server is; one fresh connection per request."""

    def __init__(self, base_url: str) -> None:
        parts = urlsplit(validate_local_base_url(base_url).rstrip("/"))
        self.https = parts.scheme == "https"
        self.host = parts.hostname or ""
        self.port = parts.port
        self.prefix = parts.path

    def connect(self, timeout: float) -> http.client.HTTPConnection:
        kind = http.client.HTTPSConnection if self.https else http.client.HTTPConnection
        conn = kind(self.host, self.port, timeout=timeout)
        conn.connect()  # OSError when nothing listens or the connect times out
        return conn

    def total_slots(self, timeout: float) -> int:
        """`total_slots` of `GET /props` (at the server root); 1 when it is unusable."""
        try:
            conn = self.connect(timeout)
            try:
                conn.request("GET", "/props")
                response = conn.getresponse()
                if response.status != http.client.OK:
                    return 1
                slots = _as_dict(json.load(response)).get("total_slots")
            finally:
                conn.close()
        except (OSError, http.client.HTTPException, ValueError, TypeError):
            return 1
        return slots if type(slots) is int and slots > 0 else 1


def served_model(base_url: str, timeout: float = MODELS_TIMEOUT_S) -> str | None:
    """The first model id of `GET /models`, None when the server does not tell.

    The id can be a host path (llama-server): use it only to talk to the server.
    """
    server = _Server(base_url)
    try:
        conn = server.connect(timeout)
        try:
            conn.request("GET", server.prefix + "/models")
            response = conn.getresponse()
            if response.status != http.client.OK:
                return None
            model_id = _as_dict(_first(_as_dict(json.load(response))["data"]))["id"]
        finally:
            conn.close()
    except (OSError, http.client.HTTPException, ValueError, LookupError, TypeError):
        return None
    return model_id if isinstance(model_id, str) and model_id else None


class OpenAICompatibleEngine:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        timeouts: Timeouts = Timeouts(),
        max_concurrency: int | None = None,
    ) -> None:
        if max_concurrency is not None and max_concurrency < 1:
            raise ValueError("max_concurrency must be at least 1")
        self._server = _Server(base_url)
        self._model = model
        self._timeouts = timeouts
        self._open: list[_Open] = []
        self._max_concurrency = max_concurrency

    @property
    def max_concurrency(self) -> int:
        """Streams the capacity scan may run at once: the user's value, else the
        `total_slots` of llama-server style `GET /props` (asked once, on first use so
        a plain stream never probes), else 1 (other servers do not tell)."""
        if self._max_concurrency is None:
            self._max_concurrency = self._server.total_slots(MODELS_TIMEOUT_S)
        return self._max_concurrency

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        opened, chat = self._start(request)
        self._open.append(opened)
        try:
            yield from self._events(opened, request.top_logprobs, chat=chat)
        finally:
            if opened in self._open:
                self._open.remove(opened)
            opened.close()

    def close(self) -> None:
        for opened in list(self._open):
            opened.close()
        self._open.clear()

    def _events(
        self, opened: _Open, limit: int, *, chat: bool
    ) -> Generator[TokenEvent, None, None]:
        waiting_first = True
        try:
            for raw in opened.response:
                line = raw.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                if waiting_first:
                    waiting_first = False
                    opened.sock.settimeout(self._timeouts.idle)
                payload = line[len("data:") :].strip()
                if payload == _DONE:
                    return
                event = _event(payload, limit, chat=chat)
                if not chat or event.text or event.logprobs:
                    yield event
        except TimeoutError as exc:
            raise self._timed_out(first=waiting_first) from exc
        except (OSError, http.client.HTTPException) as exc:
            raise _fail("the server stopped answering") from exc

    def _timed_out(self, *, first: bool) -> OpenAICompatibleError:
        if first:
            return _fail(
                f"no first token within {self._timeouts.first_token:g} s "
                "(the model may still be loading)"
            )
        return _fail(f"the server was idle for more than {self._timeouts.idle:g} s")

    def _start(self, request: GenerationRequest) -> tuple[_Open, bool]:
        if request.chat:
            opened = self._post("/chat/completions", self._chat_body(request))
            if opened.response.status not in _CHAT_REFUSED:
                return self._checked(opened), True
            opened.close()
            if request.system_prompt is not None:
                # the raw prompt would drop the system turn: a different test
                raise _fail("the server refused the chat request with a system prompt")
            # no template or no chat endpoint: the raw prompt
        return self._checked(self._post("/completions", self._raw_body(request))), False

    def _chat_body(self, request: GenerationRequest) -> dict[str, object]:
        body: dict[str, object] = {
            "model": self._model,
            "messages": request.messages(),
            "max_tokens": request.max_tokens,
            "stream": True,
        }
        if request.top_logprobs > 0:
            body |= {"logprobs": True, "top_logprobs": request.top_logprobs}
        return _with_temperature(body, request)

    def _raw_body(self, request: GenerationRequest) -> dict[str, object]:
        body: dict[str, object] = {
            "model": self._model,
            "prompt": request.prompt,
            "max_tokens": request.max_tokens,
            "stream": True,
        }
        if request.top_logprobs > 0:
            body["logprobs"] = request.top_logprobs
        return _with_temperature(body, request)

    def _post(self, path: str, body: dict[str, object]) -> _Open:
        try:
            conn = self._server.connect(self._timeouts.connect)
        except OSError as exc:  # refused, timeout, reset
            raise _fail("the server could not be reached") from exc
        # Keep the socket: http.client drops conn.sock when the response will close.
        sock = conn.sock
        assert isinstance(sock, socket.socket)  # set by connect()
        sock.settimeout(self._timeouts.first_token)  # a cold load answers late
        try:
            conn.request(
                "POST",
                self._server.prefix + path,
                body=json.dumps(body),
                headers={"Content-Type": "application/json"},
            )
            return _Open(sock, conn.getresponse())
        except TimeoutError as exc:
            conn.close()
            raise self._timed_out(first=True) from exc
        except (OSError, http.client.HTTPException) as exc:
            conn.close()
            raise _fail("the server stopped answering") from exc

    @staticmethod
    def _checked(opened: _Open) -> _Open:
        status = opened.response.status
        if not 200 <= status < 300:
            opened.close()
            raise _fail(f"the server answered with status {status}")
        return opened
