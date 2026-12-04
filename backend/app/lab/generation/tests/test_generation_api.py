"""P1.15: POST /api/lab/generate with a fake engine in the real registry."""

import threading
import time
from collections.abc import Generator, Iterator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import GenerationRequest, InferenceEngine, TokenEvent
from app.lab.engines.registry import EngineRegistry
from conftest import Login, LoginFactory

URL = "/api/lab/generate"
LOCAL_MACHINE_ID = "00000000-0000-0000-0000-000000000001"


class FakeEngine:
    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        yield TokenEvent("Hel")
        yield TokenEvent("lo")

    def close(self) -> None:
        return


GATE = threading.Event()


class SlowEngine:
    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        GATE.wait(10)
        yield TokenEvent("late")

    def close(self) -> None:
        return


def _spec(name: str, formats: frozenset[str] = frozenset({"Q4_K_M"})) -> EngineSpec:
    return EngineSpec(name, "1", EngineCapabilities(formats, frozenset(), {}, 0, False))


@pytest.fixture
def data_dir(app: Flask, tmp_path: Path) -> Iterator[Path]:
    file = tmp_path / "models" / "org" / "name" / "m.gguf"
    file.parent.mkdir(parents=True)
    file.write_bytes(b"x" * 10)
    app.extensions["lab_data_dir"] = tmp_path
    registry = EngineRegistry()
    registry.register(_spec("fake"))
    registry.register_factory("fake", lambda model, context: _engine())
    registry.register(_spec("missing"))  # declared, no factory: not installed
    registry.register(_spec("served", frozenset({"server-defined"})))
    registry.register_factory("served", lambda model, context: _engine())
    registry.register(_spec("slow"))
    registry.register_factory("slow", lambda model, context: SlowEngine())
    app.extensions["lab_engines"] = registry
    GATE.clear()
    yield tmp_path
    GATE.set()  # let a blocked job end before the database goes away
    # wait for every handler: one still writing deadlocks the next test's TRUNCATE
    runner = app.extensions["jobs_runner"]
    deadline = time.monotonic() + 15
    while runner._active and time.monotonic() < deadline:  # noqa: SLF001
        time.sleep(0.05)


def _engine() -> InferenceEngine:
    return FakeEngine()


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


def _post(
    client: FlaskClient, owner: Login, **body: object
) -> tuple[int, dict[str, object]]:
    payload = {
        "engine": "fake",
        "modelFile": "org/name/m.gguf",
        "prompt": "hi",
        **body,
    }
    response = client.post(URL, json=payload, headers=owner.headers)
    return response.status_code, response.get_json()


def test_generate_given_valid_body_returns_202_and_the_tokens_stream(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, job = _post(client, owner)

    assert status == 202
    assert job["kind"] == "generation"
    assert job["machineId"] == LOCAL_MACHINE_ID
    deadline = time.monotonic() + 10
    stream = ""
    while "event: done" not in stream and time.monotonic() < deadline:
        stream = client.get(f"/api/lab/jobs/{job['id']}/stream").get_data(as_text=True)
        time.sleep(0.05)
    assert '"text": "Hel"' in stream.replace('\\"', '"') or "Hel" in stream
    assert "event: done" in stream


def test_generate_given_a_served_model_name_returns_202(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    payload = {"engine": "served", "modelName": "llama3:8b", "prompt": "hi"}

    response = client.post(URL, json=payload, headers=owner.headers)

    assert response.status_code == 202


def test_generate_given_an_unknown_engine_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, engine="nope")

    assert status == 404
    assert body["detail"]["code"] == "engine_not_found"  # type: ignore[index]


def test_generate_given_an_engine_not_installed_returns_409(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, engine="missing")

    assert status == 409
    assert body["detail"]["code"] == "engine_not_installed"  # type: ignore[index]


def test_generate_given_a_missing_model_file_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, modelFile="org/name/other.gguf")

    assert status == 404
    assert body["detail"]["code"] == "model_file_not_found"  # type: ignore[index]


def test_generate_given_a_path_outside_the_models_folder_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, modelFile="../../secret.gguf")

    assert status == 422
    assert body["detail"]["code"] == "invalid_model_file"  # type: ignore[index]


@pytest.mark.parametrize(
    "extra",
    [
        {"modelName": "both"},  # modelFile and modelName together
        {"maxTokens": 0},
        {"maxTokens": 5000},
        {"prompt": ""},
        {"context": 10},
    ],
)
def test_generate_given_an_invalid_body_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path, extra: dict[str, object]
) -> None:
    status, _ = _post(client, owner, **extra)

    assert status == 422


def test_generate_given_neither_model_field_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    response = client.post(
        URL, json={"engine": "fake", "prompt": "hi"}, headers=owner.headers
    )

    assert response.status_code == 422


def test_generate_given_unknown_machine_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(
        client, owner, machineId="11111111-1111-1111-1111-111111111111"
    )

    assert status == 404
    assert body["detail"]["code"] == "machine_not_found"  # type: ignore[index]


def test_generate_given_no_session_returns_401(client: FlaskClient) -> None:
    assert client.post(URL, json={"engine": "fake", "prompt": "hi"}).status_code == 401


def test_generate_given_no_csrf_token_returns_403(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    payload = {"engine": "fake", "modelName": "x", "prompt": "hi"}

    assert client.post(URL, json=payload).status_code == 403


def test_generate_given_a_free_name_for_a_file_engine_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    payload = {"engine": "fake", "modelName": "/etc/passwd", "prompt": "hi"}

    response = client.post(URL, json=payload, headers=owner.headers)

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_model_kind"


def test_generate_given_a_file_for_a_server_engine_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, engine="served")

    assert status == 422
    assert body["detail"]["code"] == "invalid_model_kind"  # type: ignore[index]


def _wait_done(client: FlaskClient, job_id: object) -> None:
    deadline = time.monotonic() + 10
    stream = ""
    while "event: done" not in stream and time.monotonic() < deadline:
        stream = client.get(f"/api/lab/jobs/{job_id}/stream").get_data(as_text=True)
        time.sleep(0.05)
    time.sleep(0.2)  # the runner frees the slot right after the final status


def test_generate_given_two_live_generations_allows_them_and_refuses_the_third(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    first, _ = _post(client, owner, engine="slow")
    second, _ = _post(client, owner, engine="slow")

    status, body = _post(client, owner, engine="slow")

    assert (first, second) == (202, 202)
    assert status == 409
    assert body["detail"]["code"] == "generation_running"  # type: ignore[index]


def test_generate_given_a_finished_generation_frees_its_slot(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    _post(client, owner, engine="slow")
    _, fast = _post(client, owner)
    _wait_done(client, fast["id"])

    status, _ = _post(client, owner, engine="slow")

    assert status == 202


def test_generate_given_two_live_generations_of_another_user_returns_202(
    client: FlaskClient, login: LoginFactory, data_dir: Path
) -> None:
    other = login()
    _post(client, other, engine="slow")
    _post(client, other, engine="slow")
    owner = login()

    status, _ = _post(client, owner, engine="slow")

    assert status == 202


def test_generate_given_a_live_verified_and_a_live_plain_generation_returns_409(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    # P7.2: plain and verified generations share the two slots of their owner
    app.extensions["lab_job_handlers"] = {
        "verified_generation": lambda ctx: GATE.wait(10)
    }
    live = client.post(
        "/api/lab/jobs", json={"kind": "verified_generation"}, headers=owner.headers
    )
    second, _ = _post(client, owner, engine="slow")

    status, body = _post(client, owner)

    assert (live.status_code, second) == (202, 202)
    assert status == 409
    assert body["detail"]["code"] == "generation_running"  # type: ignore[index]
