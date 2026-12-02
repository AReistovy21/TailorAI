"""Issue 82: the OpenAI-compatible adapter declares how many streams it may run at once.

The capacity scan (P3.3) caps its parallel streams at `engine.max_concurrency`. The
user can set it; otherwise the adapter asks `GET /props` (llama-server style) and falls
back to 1 when the server does not answer it.
"""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.lab.engines.adapters.openai_compatible.engine import OpenAICompatibleEngine


class PropsServer:
    """Answers `GET /props` with `total_slots` (or a scripted raw body/status)."""

    def __init__(self, body: bytes | None, status: int = 200) -> None:
        self.paths: list[str] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802  # stdlib name
                outer.paths.append(self.path)
                if self.path != "/props" or body is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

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
def servers() -> Iterator[list[PropsServer]]:
    created: list[PropsServer] = []
    yield created
    for server in created:
        server.stop()


def _serve(servers: list[PropsServer], body: bytes | None, status: int = 200) -> str:
    server = PropsServer(body, status)
    servers.append(server)
    return server.base_url


def _slots(n: object) -> bytes:
    return json.dumps({"total_slots": n}).encode()


def test_max_concurrency_given_props_is_the_server_slot_count(
    servers: list[PropsServer],
) -> None:
    engine = OpenAICompatibleEngine(_serve(servers, _slots(3)), "m")
    assert engine.max_concurrency == 3


def test_max_concurrency_set_by_the_user_wins_and_asks_nothing(
    servers: list[PropsServer],
) -> None:
    server = PropsServer(_slots(3))
    servers.append(server)
    engine = OpenAICompatibleEngine(server.base_url, "m", max_concurrency=5)
    assert engine.max_concurrency == 5
    assert server.paths == []


@pytest.mark.parametrize("bad", [0, -2])
def test_max_concurrency_given_less_than_one_is_refused(bad: int) -> None:
    with pytest.raises(ValueError, match="max_concurrency"):
        OpenAICompatibleEngine("http://127.0.0.1:9/v1", "m", max_concurrency=bad)


def test_max_concurrency_given_a_server_without_props_is_one(
    servers: list[PropsServer],
) -> None:
    assert OpenAICompatibleEngine(_serve(servers, None), "m").max_concurrency == 1


@pytest.mark.parametrize(
    ("body", "status"),
    [
        (b"not json", 200),
        (b"[1, 2]", 200),
        (_slots("4"), 200),
        (_slots(0), 200),
        (_slots(True), 200),
        (_slots(4), 500),
    ],
)
def test_max_concurrency_given_an_unusable_props_answer_is_one(
    servers: list[PropsServer], body: bytes, status: int
) -> None:
    engine = OpenAICompatibleEngine(_serve(servers, body, status), "m")
    assert engine.max_concurrency == 1


def test_max_concurrency_given_nothing_listening_is_one() -> None:
    # port 9 (discard) is closed on a normal machine: the probe must not raise
    assert OpenAICompatibleEngine("http://127.0.0.1:9/v1", "m").max_concurrency == 1
