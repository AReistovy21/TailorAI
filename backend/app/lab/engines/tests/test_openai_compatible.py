"""P1.14: the OpenAI-compatible adapter, against a real local HTTP server (stdlib)."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.lab.engines.adapters import openai_compatible
from app.lab.engines.adapters.openai_compatible.endpoint import (
    EndpointNotLocalError,
    validate_local_base_url,
)
from app.lab.engines.adapters.openai_compatible.engine import (
    OpenAICompatibleEngine,
    OpenAICompatibleError,
)
from app.lab.engines.contract import GenerationRequest, TokenEvent, TokenLogprob
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.registry import EngineRegistry

ENV = "OPENAI_COMPATIBLE_BASE_URL"


def _chunk(text: str, top: dict[str, float] | None = None) -> str:
    choice: dict[str, object] = {"text": text, "index": 0, "finish_reason": None}
    if top is not None:
        choice["logprobs"] = {
            "tokens": [text],
            "token_logprobs": [top.get(text, 0.0)],
            "top_logprobs": [top],
        }
    return "data: " + json.dumps({"choices": [choice]}) + "\n\n"


class FakeServer:
    """Answers POST /v1/completions with a scripted SSE body and records requests."""

    def __init__(
        self, body: str = "", status: int = 200, redirect_to: str = ""
    ) -> None:
        self.requests: list[dict[str, object]] = []
        self.body, self.status, self.redirect_to = body, status, redirect_to
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802  # stdlib name
                length = int(self.headers.get("Content-Length", "0"))
                outer.requests.append(
                    {"path": self.path, "json": json.loads(self.rfile.read(length))}
                )
                if outer.redirect_to:
                    self.send_response(307)
                    self.send_header("Location", outer.redirect_to)
                    self.end_headers()
                    return
                self.send_response(outer.status)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(outer.body.encode())

            def log_message(self, *args: object) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}/v1"

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture
def servers() -> Iterator[list[FakeServer]]:
    created: list[FakeServer] = []
    yield created
    for server in created:
        server.stop()


def _serve(servers: list[FakeServer], **kwargs: object) -> FakeServer:
    server = FakeServer(**kwargs)  # type: ignore[arg-type]  # test helper
    servers.append(server)
    return server


def test_stream_given_sse_chunks_yields_tokens_with_top_logprobs(
    servers: list[FakeServer],
) -> None:
    body = (
        _chunk("Hel", {"Hel": -0.1, "He": -2.5, "Hi": -3.0})
        + _chunk("lo", {"lo": -0.2})
        + "data: [DONE]\n\n"
    )
    server = _serve(servers, body=body)
    engine = OpenAICompatibleEngine(server.base_url, "my-model")

    events = list(engine.stream(GenerationRequest("Say", max_tokens=8, top_logprobs=2)))

    assert events == [
        TokenEvent("Hel", (TokenLogprob("Hel", -0.1), TokenLogprob("He", -2.5))),
        TokenEvent("lo", (TokenLogprob("lo", -0.2),)),
    ]
    sent = server.requests[0]
    assert sent["path"] == "/v1/completions"
    assert sent["json"] == {
        "model": "my-model",
        "prompt": "Say",
        "max_tokens": 8,
        "stream": True,
        "logprobs": 2,
    }


def test_stream_given_no_logprobs_requested_does_not_ask_for_them(
    servers: list[FakeServer],
) -> None:
    server = _serve(servers, body=_chunk("Hi") + "data: [DONE]\n\n")
    engine = OpenAICompatibleEngine(server.base_url, "m")

    events = list(engine.stream(GenerationRequest("x", max_tokens=1)))

    assert events == [TokenEvent("Hi")]
    assert "logprobs" not in server.requests[0]["json"]  # type: ignore[operator]


def test_stream_given_closed_iterator_stops_and_a_new_stream_works(
    servers: list[FakeServer],
) -> None:
    server = _serve(servers, body=_chunk("a") + _chunk("b") + "data: [DONE]\n\n")
    engine = OpenAICompatibleEngine(server.base_url, "m")

    first = engine.stream(GenerationRequest("x", max_tokens=5))
    assert next(first).text == "a"
    first.close()

    assert [e.text for e in engine.stream(GenerationRequest("x", max_tokens=5))] == [
        "a",
        "b",
    ]


def test_stream_given_server_error_raises_adapter_error_without_the_body(
    servers: list[FakeServer],
) -> None:
    server = _serve(servers, body="secret internal trace", status=500)
    engine = OpenAICompatibleEngine(server.base_url, "m")

    with pytest.raises(OpenAICompatibleError) as caught:
        list(engine.stream(GenerationRequest("x", max_tokens=1)))

    assert "secret" not in str(caught.value)


def test_stream_given_nothing_listening_raises_adapter_error() -> None:
    engine = OpenAICompatibleEngine("http://127.0.0.1:1/v1", "m")

    with pytest.raises(OpenAICompatibleError):
        list(engine.stream(GenerationRequest("x", max_tokens=1)))


def test_stream_given_a_redirect_does_not_follow_it(
    servers: list[FakeServer],
) -> None:
    target = _serve(servers, body="data: [DONE]\n\n")
    redirector = _serve(servers, redirect_to=target.base_url + "/completions")
    engine = OpenAICompatibleEngine(redirector.base_url, "m")

    with pytest.raises(OpenAICompatibleError):
        list(engine.stream(GenerationRequest("x", max_tokens=1)))

    assert target.requests == []


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:11434/v1",
        "http://localhost:1234/v1",
        "http://[::1]:8000/v1",
        "http://127.0.0.2:8000/v1",
    ],
)
def test_validate_local_base_url_given_loopback_returns_it(url: str) -> None:
    assert validate_local_base_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "https://api.openai.com/v1",
        "http://192.168.1.20:8000/v1",
        "http://example.com/v1",
        "http://localhost.evil.com/v1",
        "http://127.0.0.1@evil.com/v1",
        "ftp://127.0.0.1/v1",
        "file:///etc/passwd",
        "not a url",
    ],
)
def test_validate_local_base_url_given_non_local_raises(url: str) -> None:
    with pytest.raises(EndpointNotLocalError):
        validate_local_base_url(url)


def test_engine_given_non_local_url_refuses_to_build() -> None:
    with pytest.raises(EndpointNotLocalError):
        OpenAICompatibleEngine("https://api.openai.com/v1", "gpt")


def test_register_given_local_url_in_env_installs_a_factory(
    monkeypatch: pytest.MonkeyPatch, servers: list[FakeServer]
) -> None:
    server = _serve(servers, body=_chunk("ok") + "data: [DONE]\n\n")
    monkeypatch.setenv(ENV, server.base_url)
    registry = EngineRegistry()

    openai_compatible.register(registry)

    assert [spec.name for spec in registry.specs()] == ["openai-compatible"]
    assert registry.is_installed("openai-compatible")
    engine = registry.create("openai-compatible", "served-model", 4096)
    assert [e.text for e in engine.stream(GenerationRequest("x", max_tokens=1))] == [
        "ok"
    ]
    assert server.requests[0]["json"]["model"] == "served-model"  # type: ignore[index]


def test_register_given_no_env_declares_the_engine_without_a_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(ENV, raising=False)
    registry = EngineRegistry()

    openai_compatible.register(registry)

    assert not registry.is_installed("openai-compatible")
    with pytest.raises(EngineNotInstalledError):
        registry.create("openai-compatible", "m", 4096)


def test_register_given_non_local_env_installs_no_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(ENV, "https://api.openai.com/v1")
    registry = EngineRegistry()

    openai_compatible.register(registry)

    assert [spec.name for spec in registry.specs()] == ["openai-compatible"]
    assert not registry.is_installed("openai-compatible")


def test_discovery_finds_the_adapter_without_editing_shared_files(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.lab.engines.builtin import build_registry

    monkeypatch.delenv(ENV, raising=False)

    names = [spec.name for spec in build_registry().specs()]

    assert "openai-compatible" in names
