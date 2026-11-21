"""P1.26: chat template, served model name and staged timeouts (F2, F4, F6).

Against a real local HTTP server (stdlib) that answers per path.
"""

import json
import logging
import threading
import time
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.lab.engines.adapters.openai_compatible.engine import (
    OpenAICompatibleEngine,
    OpenAICompatibleError,
    Timeouts,
    served_model,
)
from app.lab.engines.contract import GenerationRequest, TokenEvent, TokenLogprob

type Route = Callable[[BaseHTTPRequestHandler, dict[str, object]], None]
LOGGER = "app.lab.engines.adapters.openai_compatible.engine"
FAST = Timeouts(connect=1.0, first_token=1.5, idle=0.3)


def _sse(handler: BaseHTTPRequestHandler, chunks: list[str], pause: float = 0) -> None:
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream")
    handler.end_headers()
    for chunk in chunks:
        handler.wfile.write(f"data: {chunk}\n\n".encode())
        handler.wfile.flush()
        time.sleep(pause)
    handler.wfile.write(b"data: [DONE]\n\n")


def _status(handler: BaseHTTPRequestHandler, status: int, body: object = None) -> None:
    data = json.dumps(body or {"error": "no"}).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


def _delta(text: str, top: list[tuple[str, float]] | None = None) -> str:
    choice: dict[str, object] = {"index": 0, "delta": {"content": text}}
    if top is not None:
        choice["logprobs"] = {
            "content": [
                {
                    "token": text,
                    "logprob": top[0][1],
                    "top_logprobs": [{"token": t, "logprob": p} for t, p in top],
                }
            ]
        }
    return json.dumps({"choices": [choice]})


def _completion(text: str) -> str:
    return json.dumps({"choices": [{"text": text, "index": 0}]})


class Server:
    def __init__(self, routes: dict[str, Route]) -> None:
        self.requests: list[tuple[str, str, dict[str, object]]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _handle(self, method: str) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length)) if length else {}
                outer.requests.append((method, self.path, body))
                route = routes.get(f"{method} {self.path}")
                if route is None:
                    _status(self, 404)
                    return
                route(self, body)

            def do_GET(self) -> None:  # noqa: N802  # stdlib name
                self._handle("GET")

            def do_POST(self) -> None:  # noqa: N802  # stdlib name
                self._handle("POST")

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
def serve() -> Iterator[Callable[[dict[str, Route]], Server]]:
    created: list[Server] = []

    def make(routes: dict[str, Route]) -> Server:
        server = Server(routes)
        created.append(server)
        return server

    yield make
    for server in created:
        server.stop()


CHAT = "POST /v1/chat/completions"
COMPLETIONS = "POST /v1/completions"


# F4: chat requests


def test_stream_given_chat_posts_one_user_message_to_chat_completions(
    serve: Callable[[dict[str, Route]], Server],
) -> None:
    server = serve({CHAT: lambda h, b: _sse(h, [_delta("Par"), _delta("is")])})
    engine = OpenAICompatibleEngine(server.base_url, "my-model")

    events = list(engine.stream(GenerationRequest("Capital?", 8, chat=True)))

    assert events == [TokenEvent("Par"), TokenEvent("is")]
    method, path, body = server.requests[0]
    assert (method, path) == ("POST", "/v1/chat/completions")
    assert body == {
        "model": "my-model",
        "messages": [{"role": "user", "content": "Capital?"}],
        "max_tokens": 8,
        "stream": True,
    }


def test_stream_given_chat_and_top_logprobs_reads_the_chat_logprobs_shape(
    serve: Callable[[dict[str, Route]], Server],
) -> None:
    chunks = [_delta("Hel", [("Hel", -0.1), ("He", -2.5), ("Hi", -3.0)])]
    server = serve({CHAT: lambda h, b: _sse(h, chunks)})
    engine = OpenAICompatibleEngine(server.base_url, "m")

    events = list(engine.stream(GenerationRequest("x", 8, top_logprobs=2, chat=True)))

    assert events == [
        TokenEvent("Hel", (TokenLogprob("Hel", -0.1), TokenLogprob("He", -2.5)))
    ]
    body = server.requests[0][2]
    assert (body["logprobs"], body["top_logprobs"]) == (True, 2)


def test_stream_given_chat_skips_chunks_without_content(
    serve: Callable[[dict[str, Route]], Server],
) -> None:
    role = json.dumps({"choices": [{"index": 0, "delta": {"role": "assistant"}}]})
    end = json.dumps({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    server = serve({CHAT: lambda h, b: _sse(h, [role, _delta("ok"), end])})

    events = list(
        OpenAICompatibleEngine(server.base_url, "m").stream(
            GenerationRequest("x", 8, chat=True)
        )
    )

    assert events == [TokenEvent("ok")]


@pytest.mark.parametrize("status", [400, 404])
def test_stream_given_chat_refused_falls_back_to_the_raw_prompt(
    serve: Callable[[dict[str, Route]], Server], status: int
) -> None:
    server = serve(
        {
            CHAT: lambda h, b: _status(h, status),
            COMPLETIONS: lambda h, b: _sse(h, [_completion("raw")]),
        }
    )

    events = list(
        OpenAICompatibleEngine(server.base_url, "m").stream(
            GenerationRequest("x", 8, chat=True)
        )
    )

    assert events == [TokenEvent("raw")]
    assert [r[1] for r in server.requests] == [
        "/v1/chat/completions",
        "/v1/completions",
    ]
    assert server.requests[1][2]["prompt"] == "x"


def test_stream_given_chat_and_a_server_error_does_not_fall_back(
    serve: Callable[[dict[str, Route]], Server],
) -> None:
    server = serve({CHAT: lambda h, b: _status(h, 500)})

    with pytest.raises(OpenAICompatibleError):
        list(
            OpenAICompatibleEngine(server.base_url, "m").stream(
                GenerationRequest("x", 8, chat=True)
            )
        )
    assert len(server.requests) == 1


# F2: the served model name


def test_served_model_given_a_models_list_returns_the_first_id(
    serve: Callable[[dict[str, Route]], Server],
) -> None:
    models = {"object": "list", "data": [{"id": r"C:\models\a.gguf"}, {"id": "b"}]}
    server = serve({"GET /v1/models": lambda h, b: _status(h, 200, models)})

    assert served_model(server.base_url) == r"C:\models\a.gguf"


@pytest.mark.parametrize(
    "routes",
    [
        {},  # 404
        {"GET /v1/models": lambda h, b: _status(h, 200, {"data": []})},
        {"GET /v1/models": lambda h, b: _status(h, 200, {"data": "x"})},
    ],
    ids=["missing", "empty", "malformed"],
)
def test_served_model_given_no_usable_list_returns_none(
    serve: Callable[[dict[str, Route]], Server], routes: dict[str, Route]
) -> None:
    assert served_model(serve(routes).base_url) is None


def test_served_model_given_nothing_listening_returns_none() -> None:
    assert served_model("http://127.0.0.1:9/v1") is None


# F6: connect, first token and idle timeouts are separate


def _late_first_token(handler: BaseHTTPRequestHandler, body: object) -> None:
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream")
    handler.end_headers()
    handler.wfile.flush()
    time.sleep(0.8)  # a cold model load: longer than idle, shorter than first token
    handler.wfile.write(f"data: {_completion('late')}\n\n".encode())
    handler.wfile.write(b"data: [DONE]\n\n")


def _late_headers(handler: BaseHTTPRequestHandler, body: object) -> None:
    time.sleep(0.8)  # Ollama sends nothing at all while it loads the model
    _sse(handler, [_completion("late")])


@pytest.mark.parametrize("route", [_late_first_token, _late_headers])
def test_stream_given_a_cold_load_waits_past_the_idle_timeout(
    serve: Callable[[dict[str, Route]], Server], route: Route
) -> None:
    server = serve({COMPLETIONS: route})
    engine = OpenAICompatibleEngine(server.base_url, "m", timeouts=FAST)

    assert list(engine.stream(GenerationRequest("x", 8))) == [TokenEvent("late")]


def _stalls_after_one_token(handler: BaseHTTPRequestHandler, body: object) -> None:
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream")
    handler.end_headers()
    handler.wfile.write(f"data: {_completion('a')}\n\n".encode())
    handler.wfile.flush()
    time.sleep(1.0)  # longer than idle


def test_stream_given_a_stall_after_the_first_token_fails_on_the_idle_timeout(
    serve: Callable[[dict[str, Route]], Server], caplog: pytest.LogCaptureFixture
) -> None:
    server = serve({COMPLETIONS: _stalls_after_one_token})
    engine = OpenAICompatibleEngine(server.base_url, "m", timeouts=FAST)

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        stream = engine.stream(GenerationRequest("x", 8))
        assert next(stream) == TokenEvent("a")
        with pytest.raises(OpenAICompatibleError, match="idle"):
            next(stream)

    assert "idle" in caplog.text


def _never_answers(handler: BaseHTTPRequestHandler, body: object) -> None:
    time.sleep(2.5)  # longer than first token


def test_stream_given_no_first_token_in_time_fails_and_logs_why(
    serve: Callable[[dict[str, Route]], Server], caplog: pytest.LogCaptureFixture
) -> None:
    server = serve({COMPLETIONS: _never_answers})
    engine = OpenAICompatibleEngine(server.base_url, "m", timeouts=FAST)

    with (
        caplog.at_level(logging.WARNING, logger=LOGGER),
        pytest.raises(OpenAICompatibleError, match="first token"),
    ):
        list(engine.stream(GenerationRequest("x", 8)))

    assert "first token" in caplog.text
    assert "127.0.0.1" not in caplog.text


def test_default_timeouts_allow_a_cold_load_of_minutes() -> None:
    defaults = Timeouts()

    assert defaults.connect <= 15
    assert defaults.first_token >= 600
    assert defaults.idle >= 60


def test_stream_given_nothing_listening_logs_a_connect_failure(
    caplog: pytest.LogCaptureFixture,
) -> None:
    engine = OpenAICompatibleEngine("http://127.0.0.1:9/v1", "m", timeouts=FAST)

    with (
        caplog.at_level(logging.WARNING, logger=LOGGER),
        pytest.raises(OpenAICompatibleError),
    ):
        list(engine.stream(GenerationRequest("x", 8)))

    assert "could not be reached" in caplog.text
