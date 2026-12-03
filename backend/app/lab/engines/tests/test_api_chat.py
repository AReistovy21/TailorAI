"""P3.5b-4: an LLM reached through an HTTPS API with the user's own key.

The address rule is tested on its own; the engine runs against a local fake server
through the injected `url_check` (a real run always uses `validate_api_base_url`).
"""

import json
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.lab.engines.adapters.api_chat.endpoint import (
    ApiEndpointError,
    validate_api_base_url,
)
from app.lab.engines.adapters.api_chat.engine import ApiChatEngine, ApiChatError
from app.lab.engines.contract import GenerationRequest, TokenEvent

KEY = "sk-test-SECRET-123"

# The address rule


@pytest.mark.parametrize(
    "url",
    [
        "https://openrouter.ai/api/v1",
        "https://api.openai.com/v1",
        "https://gateway.example.com:8443/v1/",
        "https://8.8.8.8/v1",
    ],
)
def test_a_public_https_address_is_accepted_unchanged(url: str) -> None:
    assert validate_api_base_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "",
        "https://",
        "http://api.openai.com/v1",
        "ftp://api.openai.com/v1",
        "https://user:pass@api.openai.com/v1",
        "https://api.openai.com:notaport/v1",
        "https://localhost/v1",
        "https://127.0.0.1/v1",
        "https://[::1]/v1",
        "https://10.0.0.5/v1",
        "https://172.16.3.4/v1",
        "https://192.168.1.2/v1",
        "https://169.254.169.254/latest",
        "https://0.0.0.0/v1",
    ],
)
def test_anything_else_is_refused(url: str) -> None:
    with pytest.raises(ApiEndpointError):
        validate_api_base_url(url)


def test_the_engine_checks_the_address_when_it_is_built() -> None:
    with pytest.raises(ApiEndpointError):
        ApiChatEngine("http://127.0.0.1:9/v1", "m", KEY)


# The engine, against a local fake server


class Fake:
    def __init__(self, status: int = 200, body: object = None) -> None:
        self.status = status
        self.body = body
        self.seen: list[tuple[str, dict[str, str], dict[str, object]]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802  # stdlib name
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length)) if length else {}
                outer.seen.append((self.path, dict(self.headers.items()), payload))
                data = (
                    outer.body
                    if isinstance(outer.body, bytes)
                    else json.dumps(outer.body or {}).encode()
                )
                self.send_response(outer.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args: object) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}/v1"

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture
def serve() -> Iterator[Callable[..., Fake]]:
    made: list[Fake] = []

    def make(status: int = 200, body: object = None) -> Fake:
        fake = Fake(status, body)
        made.append(fake)
        return fake

    yield make
    for fake in made:
        fake.stop()


def answer(text: str, model: str = "gpt-x-2026-11-01") -> dict[str, object]:
    return {
        "model": model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": text}}],
    }


def engine(fake: Fake) -> ApiChatEngine:
    return ApiChatEngine(fake.url, "gpt-x", KEY, url_check=lambda u: u)


def test_one_chat_request_with_the_key_gives_the_whole_reply_as_one_event(
    serve: Callable[..., Fake],
) -> None:
    fake = serve(body=answer("hello there"))

    events = list(
        engine(fake).stream(
            GenerationRequest(
                "Question", 64, chat=True, temperature=0.0, system_prompt="Judge."
            )
        )
    )

    assert events == [TokenEvent("hello there")]
    path, headers, body = fake.seen[0]
    assert path == "/v1/chat/completions"
    assert headers["Authorization"] == f"Bearer {KEY}"
    assert body == {
        "model": "gpt-x",
        "messages": [
            {"role": "system", "content": "Judge."},
            {"role": "user", "content": "Question"},
        ],
        "max_tokens": 64,
        "temperature": 0.0,
    }


def test_without_a_temperature_the_body_carries_none(
    serve: Callable[..., Fake],
) -> None:
    fake = serve(body=answer("ok"))
    list(engine(fake).stream(GenerationRequest("x", 8, chat=True)))
    assert "temperature" not in fake.seen[0][2]


def test_the_version_the_api_declares_is_kept(serve: Callable[..., Fake]) -> None:
    fake = serve(body=answer("ok", model="gpt-x-2026-11-01"))
    api = engine(fake)
    assert api.declared_model is None  # nothing asked yet
    list(api.stream(GenerationRequest("x", 8, chat=True)))
    assert api.declared_model == "gpt-x-2026-11-01"


def test_a_raw_completion_request_is_refused_before_any_call(
    serve: Callable[..., Fake],
) -> None:
    fake = serve(body=answer("ok"))
    with pytest.raises(ApiChatError):
        list(engine(fake).stream(GenerationRequest("x", 8)))
    assert fake.seen == []


@pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 500])
def test_an_http_error_is_a_clean_error_without_the_key_or_the_body(
    serve: Callable[..., Fake], status: int
) -> None:
    fake = serve(status=status, body={"error": f"bad key {KEY} for user bob"})
    with pytest.raises(ApiChatError) as error:
        list(engine(fake).stream(GenerationRequest("x", 8, chat=True)))
    assert str(status) in str(error.value)
    assert KEY not in str(error.value) and "bob" not in str(error.value)
    assert len(fake.seen) == 1  # no fallback, no retry


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b"{}",
        json.dumps({"choices": []}).encode(),
        json.dumps({"choices": [{"message": {"content": 5}}]}).encode(),
        json.dumps({"choices": [{"message": {}}]}).encode(),
    ],
)
def test_an_unreadable_reply_is_a_clean_error(
    serve: Callable[..., Fake], body: bytes
) -> None:
    fake = serve(body=body)
    with pytest.raises(ApiChatError):
        list(engine(fake).stream(GenerationRequest("x", 8, chat=True)))


def test_a_reply_over_the_size_limit_is_refused(serve: Callable[..., Fake]) -> None:
    fake = serve(body=answer("x" * (3 * 1024 * 1024)))
    with pytest.raises(ApiChatError):
        list(engine(fake).stream(GenerationRequest("x", 8, chat=True)))


def test_a_server_that_is_not_there_is_a_clean_error_without_the_key() -> None:
    api = ApiChatEngine("http://127.0.0.1:9/v1", "m", KEY, url_check=lambda u: u)
    with pytest.raises(ApiChatError) as error:
        list(api.stream(GenerationRequest("x", 8, chat=True)))
    assert KEY not in str(error.value)


def test_the_key_is_not_in_the_repr_of_the_engine() -> None:
    api = ApiChatEngine("https://api.openai.com/v1", "m", KEY)
    assert KEY not in repr(api) and KEY not in str(api)


def test_a_closed_engine_refuses_to_stream(serve: Callable[..., Fake]) -> None:
    fake = serve(body=answer("ok"))
    api = engine(fake)
    api.close()
    with pytest.raises(ApiChatError):
        list(api.stream(GenerationRequest("x", 8, chat=True)))
    assert fake.seen == []
