"""P1.26: prompt format, empty answers, engines that serve their own model (F2, F4)."""

import json
import logging
import time
from collections.abc import Generator, Iterator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.jobs.runner import JobFailure
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import GenerationRequest, InferenceEngine, TokenEvent
from app.lab.engines.registry import EngineRegistry
from app.lab.generation.domain import ResolvedModel
from app.lab.generation.service import run_generation
from app.lab.generation.tests.test_stream_reply import FakeCtx, FakeEngine, FakeProbe
from app.lab.hardware.store import ProfileStore
from conftest import Login, LoginFactory

URL = "/api/lab/generate"


class RecordingEngine:
    def __init__(self, seen: list[GenerationRequest]) -> None:
        self.seen = seen

    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        self.seen.append(request)
        yield TokenEvent("ok")

    def close(self) -> None:
        return


def _spec(name: str, formats: frozenset[str], *, own_model: bool) -> EngineSpec:
    caps = EngineCapabilities(
        formats, frozenset(), {}, 0, False, serves_own_model=own_model
    )
    return EngineSpec(name, "1", caps)


@pytest.fixture
def seen(app: Flask, tmp_path: Path) -> Iterator[dict[str, list[object]]]:
    file = tmp_path / "models" / "org" / "name" / "m.gguf"
    file.parent.mkdir(parents=True)
    file.write_bytes(b"x" * 10)
    app.extensions["lab_data_dir"] = tmp_path
    record: dict[str, list[object]] = {"requests": [], "refs": []}
    requests: list[GenerationRequest] = record["requests"]  # type: ignore[assignment]  # test record

    def factory(model: str, context: int) -> InferenceEngine:
        record["refs"].append(model)
        return RecordingEngine(requests)

    registry = EngineRegistry()
    registry.register(_spec("file", frozenset({"Q4_K_M"}), own_model=False))
    registry.register_factory("file", factory)
    registry.register(_spec("served", frozenset({"server-defined"}), own_model=False))
    registry.register_factory("served", factory)
    registry.register(_spec("session", frozenset({"server-defined"}), own_model=True))
    registry.register_factory("session", factory)
    app.extensions["lab_engines"] = registry
    yield record


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


def _finish(client: FlaskClient, job_id: str) -> str:
    deadline = time.monotonic() + 10
    stream = ""
    while "event: done" not in stream and "event: error" not in stream:
        assert time.monotonic() < deadline, "job did not finish"
        stream = client.get(f"/api/lab/jobs/{job_id}/stream").get_data(as_text=True)
        time.sleep(0.05)
    return stream


def _start(client: FlaskClient, owner: Login, **body: object) -> str:
    payload = {"engine": "file", "modelFile": "org/name/m.gguf", "prompt": "hi"}
    response = client.post(URL, json=payload | body, headers=owner.headers)
    assert response.status_code == 202, response.get_json()
    return str(response.get_json()["id"])


# F4: the prompt format


def test_generate_given_no_prompt_format_asks_for_the_chat_template(
    client: FlaskClient, owner: Login, seen: dict[str, list[object]]
) -> None:
    _finish(client, _start(client, owner))

    (request,) = seen["requests"]
    assert request == GenerationRequest(prompt="hi", max_tokens=256, chat=True)


def test_generate_given_raw_prompt_format_sends_the_prompt_as_is(
    client: FlaskClient, owner: Login, seen: dict[str, list[object]]
) -> None:
    _finish(client, _start(client, owner, promptFormat="raw"))

    (request,) = seen["requests"]
    assert isinstance(request, GenerationRequest)
    assert request.chat is False


def test_generate_given_an_unknown_prompt_format_returns_422(
    client: FlaskClient, owner: Login, seen: dict[str, list[object]]
) -> None:
    payload = {"engine": "file", "modelFile": "org/name/m.gguf", "prompt": "hi"}
    response = client.post(
        URL, json=payload | {"promptFormat": "jinja"}, headers=owner.headers
    )

    assert response.status_code == 422


# F2: an engine that serves the model of its running session needs no name


def test_generate_given_a_session_engine_and_no_model_returns_202(
    client: FlaskClient, owner: Login, seen: dict[str, list[object]]
) -> None:
    stream = _finish(client, _start(client, owner, engine="session", modelFile=None))

    assert "event: done" in stream
    assert seen["refs"] == [""]  # the adapter finds the served name itself


def test_generate_given_a_session_engine_still_takes_a_model_name(
    client: FlaskClient, owner: Login, seen: dict[str, list[object]]
) -> None:
    _finish(
        client, _start(client, owner, engine="session", modelFile=None, modelName="m")
    )

    assert seen["refs"] == ["m"]


def test_generate_given_a_server_engine_and_no_model_name_returns_422(
    client: FlaskClient, owner: Login, seen: dict[str, list[object]]
) -> None:
    response = client.post(
        URL, json={"engine": "served", "prompt": "hi"}, headers=owner.headers
    )

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_model_kind"


def test_generate_given_both_model_fields_still_returns_422(
    client: FlaskClient, owner: Login, seen: dict[str, list[object]]
) -> None:
    body = {"engine": "session", "modelFile": "org/name/m.gguf", "modelName": "m"}
    response = client.post(URL, json=body | {"prompt": "hi"}, headers=owner.headers)

    assert response.status_code == 422


# F4: a finished generation with zero tokens says so


def _run(tmp_path: Path, engine: FakeEngine) -> FakeCtx:
    ctx = FakeCtx()
    run_generation(
        ctx,
        lambda: engine,
        GenerationRequest(prompt="hi", max_tokens=10),
        ResolvedModel("/m.gguf", None),
        FakeProbe([]),
        ProfileStore(tmp_path),
    )
    return ctx


def test_run_generation_given_zero_tokens_marks_the_done_line_empty_answer(
    tmp_path: Path,
) -> None:
    ctx = _run(tmp_path, FakeEngine([]))

    assert json.loads(ctx.logs[-1]) == {
        "done": {
            "tokens": 0,
            "tokensPerSecond": None,
            "calibrated": False,
            "warning": "empty_answer",
        }
    }


def test_run_generation_given_tokens_has_no_warning(tmp_path: Path) -> None:
    ctx = _run(tmp_path, FakeEngine(["a", "b"]))

    assert "warning" not in json.loads(ctx.logs[-1])["done"]


# F6: a failure leaves a path-free line in the backend log


class FailingEngine(FakeEngine):
    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        raise OSError(r"C:\Users\someone\models\secret.gguf: timed out")
        yield TokenEvent("never")


def test_run_generation_given_an_engine_failure_logs_the_error_kind_without_paths(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with (
        caplog.at_level(logging.WARNING, logger="app.lab.generation.service"),
        pytest.raises(JobFailure),
    ):
        _run(tmp_path, FailingEngine([]))

    assert "generation failed: OSError" in caplog.text
    assert "secret" not in caplog.text
    assert "Users" not in caplog.text
