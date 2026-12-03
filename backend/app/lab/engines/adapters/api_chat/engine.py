"""InferenceEngine over a hosted chat API: one non-streaming request per call.

Errors name the status or the cause only: never the key, the body or the URL path.
"""

import http.client
import json
import logging
from collections.abc import Callable, Generator
from urllib.parse import urlsplit

from app.lab.engines.adapters.api_chat.endpoint import validate_api_base_url
from app.lab.engines.contract import GenerationRequest, TokenEvent

CONNECT_TIMEOUT_S = 10.0
READ_TIMEOUT_S = 120.0
MAX_BODY_BYTES = 2 * 1024 * 1024

logger = logging.getLogger(__name__)


class ApiChatError(Exception):
    """The API could not be reached or answered something unusable."""


def _fail(reason: str) -> ApiChatError:
    logger.warning("api-chat engine: %s", reason)
    return ApiChatError(reason)


class ApiChatEngine:
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
        *,
        url_check: Callable[[str], str] = validate_api_base_url,
    ) -> None:
        if not (api_key and api_key.isascii() and api_key.isprintable()):
            raise _fail("the API key is not valid")  # never the value
        parts = urlsplit(url_check(base_url).rstrip("/"))
        self._https = parts.scheme == "https"
        self._host = parts.hostname or ""
        self._port = parts.port
        self._prefix = parts.path
        self._model = model
        self._api_key = api_key
        self._closed = False
        self.declared_model: str | None = None

    def __repr__(self) -> str:
        return f"ApiChatEngine(model={self._model!r})"

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        if self._closed:
            raise _fail("the engine is closed")
        if not request.chat:
            raise _fail("the API takes chat requests only")
        data = self._post(request)
        try:
            payload = json.loads(data)
            content = payload["choices"][0]["message"]["content"]
            model = payload.get("model")
        except (
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            AttributeError,
            RecursionError,
        ) as exc:
            raise _fail("the API sent an unreadable reply") from exc
        if not isinstance(content, str):
            raise _fail("the API sent an unreadable reply")
        if isinstance(model, str):
            self.declared_model = model
        yield TokenEvent(content)

    def close(self) -> None:
        self._closed = True

    def _post(self, request: GenerationRequest) -> bytes:
        body: dict[str, object] = {
            "model": self._model,
            "messages": request.messages(),
            "max_tokens": request.max_tokens,
        }
        if request.temperature is not None:
            body["temperature"] = request.temperature
        kind = (
            http.client.HTTPSConnection if self._https else http.client.HTTPConnection
        )
        conn = kind(self._host, self._port, timeout=CONNECT_TIMEOUT_S)
        try:
            conn.connect()
            if conn.sock is not None:
                conn.sock.settimeout(READ_TIMEOUT_S)
            conn.request(
                "POST",
                self._prefix + "/chat/completions",
                body=json.dumps(body),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self._api_key}",
                },
            )
            response = conn.getresponse()
            if not 200 <= response.status < 300:
                raise _fail(f"the API answered with status {response.status}")
            data = response.read(MAX_BODY_BYTES + 1)
        except TimeoutError:
            raise _fail("the API timed out") from None
        except (OSError, ValueError, http.client.HTTPException):
            # from None: the cause may hold the URL path or a header value (the key)
            raise _fail("the API could not be reached") from None
        finally:
            conn.close()
        if len(data) > MAX_BODY_BYTES:
            raise _fail("the API reply is too large")
        return data
