"""Starting, health-checking and stopping a real child process on a free port."""

import socket
import sys
import time

import pytest

from app.lab.engines.manager.errors import EngineStartError
from app.lab.engines.manager.processes import free_port, launch, wait_healthy

# A tiny server: prints "ready", answers 200 on every path, sleeps forever.
SERVER = """
import http.server, sys
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass
print("ready", flush=True)
http.server.HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
"""


def test_free_port_returns_a_port_that_can_be_bound() -> None:
    port = free_port()

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))


def test_launch_then_wait_healthy_then_stop_ends_the_process() -> None:
    port = free_port()
    lines: list[str] = []
    process = launch([sys.executable, "-c", SERVER, str(port)], lines.append)
    try:
        wait_healthy(f"http://127.0.0.1:{port}/health", process, timeout=15)
        assert process.is_alive()
    finally:
        process.stop(grace=5)

    assert not process.is_alive()
    deadline = time.monotonic() + 5
    while "ready" not in lines and time.monotonic() < deadline:
        time.sleep(0.05)
    assert "ready" in lines  # the output reached the log callback


def test_wait_healthy_given_a_process_that_exits_raises() -> None:
    process = launch([sys.executable, "-c", "print('bye')"], lambda line: None)

    with pytest.raises(EngineStartError):
        wait_healthy(f"http://127.0.0.1:{free_port()}/health", process, timeout=15)


def test_wait_healthy_given_a_server_that_never_answers_raises_and_stops_it() -> None:
    process = launch(
        [sys.executable, "-c", "import time; time.sleep(60)"], lambda line: None
    )

    with pytest.raises(EngineStartError):
        wait_healthy(
            f"http://127.0.0.1:{free_port()}/health", process, timeout=1.0
        )

    assert not process.is_alive()


def test_stop_given_a_process_already_gone_does_nothing() -> None:
    process = launch([sys.executable, "-c", "pass"], lambda line: None)
    process.stop(grace=5)

    process.stop(grace=5)

    assert not process.is_alive()


def test_launch_given_a_missing_binary_raises_engine_start_error() -> None:
    with pytest.raises(EngineStartError):
        launch(["/definitely/not/a/binary"], lambda line: None)


def test_wait_healthy_refuses_a_url_that_is_not_loopback() -> None:
    process = launch([sys.executable, "-c", "import time; time.sleep(5)"], lambda line: None)
    try:
        with pytest.raises(EngineStartError):
            wait_healthy("http://example.com/health", process, timeout=1.0)
    finally:
        process.stop(grace=2)
