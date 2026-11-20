"""P1.11: POST /api/lab/generate answers through an engine the manager started."""

import json
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.lab.engines.manager.domain import InferenceConfig
from app.lab.engines.manager.tests.engine_manager_fakes import github_entry
from app.lab.engines.manager.tests.test_manager import SHA, Rig
from app.lab.engines.manager.wiring import MANAGED_ENGINE, register_managed_engine
from app.lab.engines.registry import EngineRegistry
from conftest import Login, LoginFactory


class _CompletionsHandler(BaseHTTPRequestHandler):
    """The streaming /v1/completions of an OpenAI-compatible server."""

    def do_POST(self) -> None:  # noqa: N802  # stdlib name
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.send_response(200 if self.path == "/v1/completions" else 404)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for text in ("Hel", "lo"):
            chunk = json.dumps({"choices": [{"text": text}]})
            self.wfile.write(f"data: {chunk}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *args: object) -> None:
        return


@pytest.fixture
def server_port() -> Iterator[int]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _CompletionsHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


def test_generate_with_the_managed_engine_streams_the_started_servers_reply(
    app: Flask,
    client: FlaskClient,
    login: LoginFactory,
    tmp_path: Path,
    server_port: int,
) -> None:
    owner: Login = login()
    rig = Rig(tmp_path, [github_entry(SHA)])
    rig.ports = iter([server_port])  # the manager "starts" the stub server below
    rig.manager.install_remote_engine("llama.cpp")
    model = str(rig.models / "m.gguf")
    rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))
    registry = EngineRegistry()
    register_managed_engine(registry, rig.manager)
    app.extensions["lab_engines"] = registry
    app.extensions["lab_data_dir"] = tmp_path

    response = client.post(
        "/api/lab/generate",
        json={"engine": MANAGED_ENGINE, "modelName": "m", "prompt": "hi"},
        headers=owner.headers,
    )

    assert response.status_code == 202
    job_id = response.get_json()["id"]
    deadline = time.monotonic() + 10
    stream = ""
    while "event: done" not in stream and "event: error" not in stream:
        assert time.monotonic() < deadline, "job did not finish"
        stream = client.get(f"/api/lab/jobs/{job_id}/stream").get_data(as_text=True)
        time.sleep(0.05)
    assert "event: done" in stream
    assert "Hel" in stream
    assert "lo" in stream
