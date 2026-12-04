"""P7.2: POST /api/lab/verifications and /api/lab/verified-generations."""

import json
import threading
import time
from collections.abc import Generator, Iterator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.errors import ServiceUnavailableError
from app.core.jobs import router as jobs_router
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.engines.registry import EngineRegistry
from app.lab.sandbox.service import SandboxResult
from app.lab.verification.tests.fakes import FakeSandbox
from conftest import Login, LoginFactory

VERIFY = "/api/lab/verifications"
VERIFIED = "/api/lab/verified-generations"
GENERATE = "/api/lab/generate"
LOCAL_MACHINE_ID = "00000000-0000-0000-0000-000000000001"
OTHER_MACHINE_ID = "11111111-1111-1111-1111-111111111111"

GATE = threading.Event()
REQUESTS: list[GenerationRequest] = []


class AnswerEngine:
    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        REQUESTS.append(request)
        yield TokenEvent("```python\nprint(1)\n")
        yield TokenEvent("```")

    def close(self) -> None:
        return


class SlowEngine:
    def stream(self, request: GenerationRequest) -> Generator[TokenEvent, None, None]:
        GATE.wait(10)
        yield TokenEvent("print(1)")

    def close(self) -> None:
        return


def _spec(name: str) -> EngineSpec:
    return EngineSpec(
        name, "1", EngineCapabilities(frozenset({"Q4_K_M"}), frozenset(), {}, 0, False)
    )


@pytest.fixture
def sandbox(app: Flask) -> FakeSandbox:
    fake = FakeSandbox()
    app.extensions["lab_sandbox"] = fake
    return fake


@pytest.fixture
def data_dir(app: Flask, tmp_path: Path, sandbox: FakeSandbox) -> Iterator[Path]:
    file = tmp_path / "models" / "org" / "name" / "m.gguf"
    file.parent.mkdir(parents=True)
    file.write_bytes(b"x" * 10)
    app.extensions["lab_data_dir"] = tmp_path
    registry = EngineRegistry()
    registry.register(_spec("fake"))
    registry.register_factory("fake", lambda model, context: AnswerEngine())
    registry.register(_spec("missing"))  # declared, no factory: not installed
    registry.register(_spec("slow"))
    registry.register_factory("slow", lambda model, context: SlowEngine())
    app.extensions["lab_engines"] = registry
    GATE.clear()
    REQUESTS.clear()
    yield tmp_path
    GATE.set()  # let a blocked job end before the database goes away
    time.sleep(0.3)


@pytest.fixture(autouse=True)
def fast_stream(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jobs_router, "sleep", lambda _seconds: time.sleep(0.01))


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


def _verify(
    client: FlaskClient, owner: Login, **body: object
) -> tuple[int, dict[str, object]]:
    payload = {"language": "python", "code": "print(1)\n", "gates": ["syntax"], **body}
    response = client.post(VERIFY, json=payload, headers=owner.headers)
    return response.status_code, response.get_json()


def _verified(
    client: FlaskClient, owner: Login, **body: object
) -> tuple[int, dict[str, object]]:
    payload = {
        "engine": "fake",
        "modelFile": "org/name/m.gguf",
        "prompt": "write hello world",
        "language": "python",
        "gates": ["syntax"],
        **body,
    }
    response = client.post(VERIFIED, json=payload, headers=owner.headers)
    return response.status_code, response.get_json()


def _events(client: FlaskClient, job_id: object) -> list[tuple[str, dict[str, object]]]:
    body = client.get(f"/api/lab/jobs/{job_id}/stream").get_data(as_text=True)
    events = []
    for block in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events


def _log_lines(events: list[tuple[str, dict[str, object]]]) -> list[dict[str, object]]:
    return [json.loads(str(data["line"])) for name, data in events if name == "log"]


def _code(body: dict[str, object]) -> object:
    return body["detail"]["code"]  # type: ignore[index]


# --- POST /api/lab/verifications -----------------------------------------------


def test_verify_given_all_gates_returns_202_and_streams_one_line_per_gate_then_done(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    status, job = _verify(client, owner, gates=["execute", "lint", "syntax"])

    assert status == 202
    assert job["kind"] == "verification"
    assert job["machineId"] == LOCAL_MACHINE_ID
    events = _events(client, job["id"])
    lines = _log_lines(events)
    assert [line.get("gate") for line in lines[:-1]] == ["syntax", "lint", "execute"]
    assert all(line["passed"] is True for line in lines[:-1])
    assert all(isinstance(line["message"], str) for line in lines[:-1])
    assert lines[-1] == {"done": {"passed": True, "failedGate": None}}
    assert events[-1][0] == "done"


def test_verify_given_a_failing_gate_reports_it_in_done_and_the_job_succeeds(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.results["python"] = SandboxResult(
        3, "", "", timed_out=False, truncated=False
    )

    _, job = _verify(client, owner, gates=["syntax", "execute"])

    events = _events(client, job["id"])
    assert _log_lines(events)[-1] == {
        "done": {"passed": False, "failedGate": "execute"}
    }
    assert events[-1][0] == "done"


def test_verify_given_json_syntax_only_needs_no_sandbox(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.available = False

    status, job = _verify(client, owner, language="json", code='{"a": 1}')

    assert status == 202
    assert _log_lines(_events(client, job["id"]))[-1] == {
        "done": {"passed": True, "failedGate": None}
    }


@pytest.mark.parametrize("gate", ["lint", "execute"])
def test_verify_given_no_sandbox_returns_409_before_queueing(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox, gate: str
) -> None:
    sandbox.available = False

    status, body = _verify(client, owner, gates=["syntax", gate])

    assert status == 409
    assert _code(body) == "sandbox_unavailable"
    assert sandbox.calls == []


@pytest.mark.parametrize("gate", ["lint", "execute"])
def test_verify_given_a_sandbox_gate_on_json_returns_422_gate_not_supported(
    client: FlaskClient, owner: Login, data_dir: Path, gate: str
) -> None:
    status, body = _verify(client, owner, language="json", code="{}", gates=[gate])

    assert status == 422
    assert _code(body) == "gate_not_supported"


def test_verify_given_the_sandbox_fails_at_run_time_fails_the_job(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    class Gone(FakeSandbox):
        def run(self, *args: object, **kwargs: object) -> SandboxResult:
            raise ServiceUnavailableError("sandbox_unavailable", "gone")

    app.extensions["lab_sandbox"] = Gone()

    _, job = _verify(client, owner, gates=["execute"])

    name, data = _events(client, job["id"])[-1]
    assert name == "error"
    assert data["code"] == "sandbox_unavailable"


@pytest.mark.parametrize(
    "body",
    [
        {"language": "python", "gates": ["syntax"]},
        {"language": "python", "code": "", "gates": ["syntax"]},
        {"language": "python", "code": "x" * 20001, "gates": ["syntax"]},
        {"language": "ruby", "code": "x", "gates": ["syntax"]},
        {"language": "python", "code": "x", "gates": []},
        {"language": "python", "code": "x", "gates": ["syntax", "syntax"]},
        {"language": "python", "code": "x", "gates": ["compile"]},
        {"language": "python", "code": "x", "gates": ["syntax"], "timeoutSeconds": 0},
        {"language": "python", "code": "x", "gates": ["syntax"], "timeoutSeconds": 31},
        {"language": "python", "code": "x", "gates": ["syntax"], "extra": 1},
    ],
)
def test_verify_given_an_invalid_body_returns_422_validation_list(
    client: FlaskClient, owner: Login, data_dir: Path, body: dict[str, object]
) -> None:
    response = client.post(VERIFY, json=body, headers=owner.headers)

    assert response.status_code == 422
    assert isinstance(response.get_json()["detail"], list)


def test_verify_given_unknown_machine_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _verify(client, owner, machineId=OTHER_MACHINE_ID)

    assert status == 404
    assert _code(body) == "machine_not_found"


def test_verify_given_no_session_returns_401(client: FlaskClient) -> None:
    body = {"language": "python", "code": "x", "gates": ["syntax"]}

    assert client.post(VERIFY, json=body).status_code == 401


def test_verify_given_no_csrf_token_returns_403(
    client: FlaskClient, owner: Login
) -> None:
    body = {"language": "python", "code": "x", "gates": ["syntax"]}

    assert client.post(VERIFY, json=body).status_code == 403


# --- POST /api/lab/verified-generations ------------------------------------------


def test_verified_given_valid_body_returns_202_and_streams_attempts_then_done(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    status, job = _verified(client, owner, gates=["syntax", "execute"])

    assert status == 202
    assert job["kind"] == "verified_generation"
    assert job["machineId"] == LOCAL_MACHINE_ID
    events = _events(client, job["id"])
    lines = _log_lines(events)
    assert lines[0]["attempt"] == 1
    assert lines[0]["temperature"] == pytest.approx(0.2)
    assert [g["gate"] for g in lines[0]["gates"]] == ["syntax", "execute"]  # type: ignore[attr-defined]
    assert lines[-1]["done"] == {
        "passed": True,
        "attempts": 1,
        "code": "print(1)\n",
        "codeTruncated": False,
    }
    assert events[-1][0] == "done"
    assert sandbox.calls[0].code_seen == "print(1)\n"
    assert REQUESTS[0].max_tokens == 512
    assert REQUESTS[0].chat is True


def test_verified_given_an_unknown_engine_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _verified(client, owner, engine="nope")

    assert status == 404
    assert _code(body) == "engine_not_found"


def test_verified_given_an_engine_not_installed_returns_409(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _verified(client, owner, engine="missing")

    assert status == 409
    assert _code(body) == "engine_not_installed"


def test_verified_given_a_missing_model_file_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _verified(client, owner, modelFile="org/name/absent.gguf")

    assert status == 404
    assert _code(body) == "model_file_not_found"


def test_verified_given_unknown_machine_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _verified(client, owner, machineId=OTHER_MACHINE_ID)

    assert status == 404
    assert _code(body) == "machine_not_found"


def test_verified_given_a_grammar_on_an_engine_without_grammar_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _verified(client, owner, grammar='root ::= "x"')

    assert status == 422
    assert _code(body) == "constraint_not_supported"


def test_verified_given_a_sandbox_gate_on_json_returns_422_gate_not_supported(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _verified(client, owner, language="json", gates=["execute"])

    assert status == 422
    assert _code(body) == "gate_not_supported"


def test_verified_given_no_sandbox_returns_409_sandbox_unavailable(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.available = False

    status, body = _verified(client, owner, gates=["lint"])

    assert status == 409
    assert _code(body) == "sandbox_unavailable"
    assert REQUESTS == []


def test_verified_given_a_live_generation_returns_409_generation_running(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    first = client.post(
        GENERATE,
        json={"engine": "slow", "modelFile": "org/name/m.gguf", "prompt": "hi"},
        headers=owner.headers,
    )

    status, body = _verified(client, owner)

    assert first.status_code == 202
    assert status == 409
    assert _code(body) == "generation_running"


def test_generate_given_a_live_verified_generation_returns_409_generation_running(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    first, _ = _verified(client, owner, engine="slow")

    response = client.post(
        GENERATE,
        json={"engine": "fake", "modelFile": "org/name/m.gguf", "prompt": "hi"},
        headers=owner.headers,
    )

    assert first == 202
    assert response.status_code == 409
    assert _code(response.get_json()) == "generation_running"


def test_verified_given_a_live_verified_generation_returns_409(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    first, _ = _verified(client, owner, engine="slow")

    status, body = _verified(client, owner, engine="slow")

    assert first == 202
    assert status == 409
    assert _code(body) == "generation_running"


@pytest.mark.parametrize(
    "extra",
    [
        {"maxAttempts": 0},
        {"maxAttempts": 6},
        {"temperatureStart": 1.1},
        {"temperatureStep": 0.01},
        {"temperatureStep": 0.6},
        {"timeoutSeconds": 31},
        {"gates": []},
        {"language": "ruby"},
        {"prompt": ""},
        {"maxTokens": 2049},
        {"grammar": 'root ::= "x"', "jsonSchema": {"type": "string"}},
        {"modelName": "x"},
        {"unknown": True},
    ],
)
def test_verified_given_an_invalid_body_returns_422_validation_list(
    client: FlaskClient, owner: Login, data_dir: Path, extra: dict[str, object]
) -> None:
    payload = {
        "engine": "fake",
        "modelFile": "org/name/m.gguf",
        "prompt": "p",
        "language": "python",
        "gates": ["syntax"],
        **extra,
    }

    response = client.post(VERIFIED, json=payload, headers=owner.headers)

    assert response.status_code == 422
    assert isinstance(response.get_json()["detail"], list)


def test_verified_given_no_session_returns_401(client: FlaskClient) -> None:
    assert client.post(VERIFIED, json={"engine": "fake"}).status_code == 401


def test_verified_given_no_csrf_token_returns_403(
    client: FlaskClient, owner: Login
) -> None:
    assert client.post(VERIFIED, json={"engine": "fake"}).status_code == 403
