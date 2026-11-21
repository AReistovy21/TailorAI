"""P1.26 F2: the managed engine finds the served model name itself.

llama-server reports the absolute model path as its model id: the adapter reads it
from `GET /v1/models` and sends it back, so the user never types it and the path
never leaves the backend.
"""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.lab.engines.contract import GenerationRequest
from app.lab.engines.manager.domain import InferenceConfig
from app.lab.engines.manager.tests.engine_manager_fakes import github_entry
from app.lab.engines.manager.tests.test_manager import SHA, Rig
from app.lab.engines.manager.wiring import MANAGED_ENGINE, register_managed_engine
from app.lab.engines.registry import EngineRegistry

SERVED_ID = r"C:\Users\someone\models\m.gguf"


class _Server:
    def __init__(self, models_status: int) -> None:
        self.models: list[str] = []
        self.lists_models = models_status == 200
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802  # stdlib name
                body = json.dumps({"data": [{"id": SERVED_ID}]}).encode()
                ok = self.path == "/v1/models" and models_status == 200
                self.send_response(200 if ok else 404)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self) -> None:  # noqa: N802  # stdlib name
                length = int(self.headers.get("Content-Length", "0"))
                outer.models.append(str(json.loads(self.rfile.read(length))["model"]))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                chunk = json.dumps({"choices": [{"text": "ok"}]})
                self.wfile.write(f"data: {chunk}\n\ndata: [DONE]\n\n".encode())

            def log_message(self, *args: object) -> None:
                return

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


@pytest.fixture(params=[200, 404], ids=["models_listed", "no_models_endpoint"])
def server(request: pytest.FixtureRequest) -> Iterator[_Server]:
    started = _Server(request.param)
    yield started
    started.http.shutdown()
    started.http.server_close()


def _registry(tmp_path: Path, port: int) -> EngineRegistry:
    rig = Rig(tmp_path, [github_entry(SHA)])
    rig.ports = iter([port])
    rig.manager.install_remote_engine("llama.cpp")
    model = str(rig.models / "m.gguf")
    rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))
    registry = EngineRegistry()
    register_managed_engine(registry, rig.manager)
    return registry


def test_the_managed_engine_declares_it_serves_its_own_model(tmp_path: Path) -> None:
    registry = EngineRegistry()
    register_managed_engine(registry, Rig(tmp_path, []).manager)

    (spec,) = registry.specs()
    assert spec.capabilities.serves_own_model is True


@pytest.mark.parametrize("given", ["", "whatever the user typed"])
def test_managed_engine_sends_the_served_id_or_falls_back_to_the_given_name(
    tmp_path: Path, server: _Server, given: str
) -> None:
    port = server.http.server_address[1]
    engine = _registry(tmp_path, port).create(MANAGED_ENGINE, given, 4096)

    events = list(engine.stream(GenerationRequest("hi", 4)))

    assert [e.text for e in events] == ["ok"]
    expected = SERVED_ID if server.lists_models else given
    assert server.models == [expected]  # what the server received as "model"
