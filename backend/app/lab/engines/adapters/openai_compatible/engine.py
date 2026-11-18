"""InferenceEngine over the streaming /completions API of a local OpenAI server."""

import json
import urllib.request
from collections.abc import Generator
from http.client import HTTPResponse

from app.lab.engines.adapters.openai_compatible.endpoint import validate_local_base_url
from app.lab.engines.contract import GenerationRequest, TokenEvent, TokenLogprob

# A silent server must not hang a job: each socket read waits at most this long.
TIMEOUT_SECONDS = 60.0
_DONE = "[DONE]"


class OpenAICompatibleError(Exception):
    """The local server could not be reached or answered something unusable."""


def _opener() -> urllib.request.OpenerDirector:
    # No HTTPRedirectHandler and no HTTPErrorProcessor: a 3xx comes back as is.
    opener = urllib.request.OpenerDirector()
    opener.add_handler(urllib.request.HTTPHandler())
    opener.add_handler(urllib.request.HTTPSHandler())
    return opener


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


def _logprobs(choice: dict[str, object], limit: int) -> tuple[TokenLogprob, ...]:
    if limit <= 0 or not choice.get("logprobs"):
        return ()
    top = _as_dict(_first(_as_dict(choice["logprobs"])["top_logprobs"]))
    ranked = sorted(
        ((token, _as_float(lp)) for token, lp in top.items()),
        key=lambda item: item[1],
        reverse=True,
    )
    return tuple(TokenLogprob(token, lp) for token, lp in ranked[:limit])


def _event(payload: str, limit: int) -> TokenEvent:
    try:
        choice = _as_dict(_first(_as_dict(json.loads(payload))["choices"]))
        return TokenEvent(str(choice["text"]), _logprobs(choice, limit))
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise OpenAICompatibleError("the server sent an unreadable chunk") from exc


class OpenAICompatibleEngine:
    def __init__(self, base_url: str, model: str) -> None:
        self._url = validate_local_base_url(base_url).rstrip("/") + "/completions"
        self._model = model
        self._opener = _opener()
        self._open: set[HTTPResponse] = set()

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        response = self._post(request)
        self._open.add(response)
        try:
            for raw in response:
                line = raw.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                payload = line[len("data:") :].strip()
                if payload == _DONE:
                    return
                yield _event(payload, request.top_logprobs)
        except OSError as exc:  # includes socket timeouts
            raise OpenAICompatibleError("the server stopped answering") from exc
        finally:
            self._open.discard(response)
            response.close()

    def close(self) -> None:
        for response in list(self._open):
            response.close()
        self._open.clear()

    def _post(self, request: GenerationRequest) -> HTTPResponse:
        body: dict[str, object] = {
            "model": self._model,
            "prompt": request.prompt,
            "max_tokens": request.max_tokens,
            "stream": True,
        }
        if request.top_logprobs > 0:
            body["logprobs"] = request.top_logprobs
        http_request = urllib.request.Request(
            self._url,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            response: HTTPResponse = self._opener.open(
                http_request, timeout=TIMEOUT_SECONDS
            )
        except OSError as exc:  # refused, timeout, reset
            raise OpenAICompatibleError("the server could not be reached") from exc
        if not 200 <= response.status < 300:
            status = response.status
            response.close()
            raise OpenAICompatibleError(f"the server answered with status {status}")
        return response
