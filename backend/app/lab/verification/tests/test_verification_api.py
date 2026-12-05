"""P7.2: POST /api/lab/verifications and /api/lab/verified-generations."""

import json
import threading
import time
import uuid
from collections.abc import Generator, Iterator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.errors import DomainError, ServiceUnavailableError
from app.core.jobs import router as jobs_router
from app.core.jobs.runner import JobContext
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.engines.registry import EngineRegistry
from app.lab.sandbox.service import SandboxResult
from app.lab.verification import service
from app.lab.verification.tests.fakes import FakeSandbox
from conftest import Login, LoginFactory, create_user, run, sessionmaker_of

VERIFY = "/api/lab/verifications"
VERIFIED = "/api/lab/verified-generations"
GENERATE = "/api/lab/generate"
LOCAL_MACHINE_ID = "00000000-0000-0000-0000-000000000001"
OTHER_MACHINE_ID = "11111111-1111-1111-1111-111111111111"

GATE = threading.Event()
HOLD = threading.Event()  # keeps a fake sandbox run going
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
    HOLD.clear()
    REQUESTS.clear()
    yield tmp_path
    GATE.set()  # let a blocked job end before the database goes away
    HOLD.set()
    # wait for every handler: one still writing deadlocks the next test's TRUNCATE
    runner = app.extensions["jobs_runner"]
    deadline = time.monotonic() + 15
    while runner._active and time.monotonic() < deadline:  # noqa: SLF001
        time.sleep(0.05)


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
        {"language": "python", "code": "x", "gates": ["syntax"], "timeoutSeconds": 901},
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


def _slow_generate(client: FlaskClient, owner: Login) -> int:
    response = client.post(
        GENERATE,
        json={"engine": "slow", "modelFile": "org/name/m.gguf", "prompt": "hi"},
        headers=owner.headers,
    )
    return response.status_code


def test_verified_given_two_live_generations_returns_409_generation_running(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    live = (_slow_generate(client, owner), _slow_generate(client, owner))

    status, body = _verified(client, owner)

    assert live == (202, 202)
    assert status == 409
    assert _code(body) == "generation_running"


def test_generate_given_two_live_verified_generations_returns_409(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    first, _ = _verified(client, owner, engine="slow")
    second, _ = _verified(client, owner, engine="slow")

    response = client.post(
        GENERATE,
        json={"engine": "fake", "modelFile": "org/name/m.gguf", "prompt": "hi"},
        headers=owner.headers,
    )

    assert (first, second) == (202, 202)
    assert response.status_code == 409
    assert _code(response.get_json()) == "generation_running"


def test_verified_given_one_live_generation_and_one_verified_refuses_the_third(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    plain = _slow_generate(client, owner)
    verified, _ = _verified(client, owner, engine="slow")

    status, body = _verified(client, owner, engine="slow")

    assert (plain, verified) == (202, 202)
    assert status == 409
    assert _code(body) == "generation_running"


def test_verified_given_two_live_of_another_user_returns_202(
    client: FlaskClient, login: LoginFactory, data_dir: Path
) -> None:
    other = login()
    _verified(client, other, engine="slow")
    _verified(client, other, engine="slow")
    owner = login()

    status, _ = _verified(client, owner, engine="slow")

    assert status == 202


def test_verified_given_a_finished_verified_generation_frees_its_slot(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    _verified(client, owner, engine="slow")
    _, fast = _verified(client, owner)
    _events(client, fast["id"])
    time.sleep(0.2)  # the runner frees the slot right after the final status

    status, _ = _verified(client, owner, engine="slow")

    assert status == 202


# --- two live verifications per user ---------------------------------------------


def test_verify_given_two_live_verifications_refuses_the_third_with_409(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.hold = HOLD
    first, _ = _verify(client, owner, gates=["execute"])
    second, _ = _verify(client, owner, gates=["execute"])

    status, body = _verify(client, owner, gates=["execute"])

    assert (first, second) == (202, 202)
    assert status == 409
    assert _code(body) == "verification_running"


def test_verify_given_a_finished_verification_frees_its_slot(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    _, done = _verify(client, owner)
    _events(client, done["id"])
    time.sleep(0.2)  # the runner frees the slot right after the final status
    sandbox.hold = HOLD
    _verify(client, owner, gates=["execute"])

    status, _ = _verify(client, owner, gates=["execute"])

    assert status == 202


def test_verify_given_two_live_verifications_of_another_user_returns_202(
    client: FlaskClient, login: LoginFactory, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.hold = HOLD
    other = login()
    _verify(client, other, gates=["execute"])
    _verify(client, other, gates=["execute"])
    owner = login()

    status, _ = _verify(client, owner, gates=["execute"])

    assert status == 202


def test_verify_and_generation_slots_are_counted_apart(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.hold = HOLD
    _verify(client, owner, gates=["execute"])
    _verify(client, owner, gates=["execute"])

    generation = _slow_generate(client, owner)
    verified, _ = _verified(client, owner, engine="slow")

    assert (generation, verified) == (202, 202)


# --- timeoutSeconds 1..900 -------------------------------------------------------


@pytest.mark.parametrize(("timeout", "sandbox_timeout"), [(1, 6), (900, 905)])
def test_verify_given_a_timeout_at_the_bounds_gives_execute_plus_5_s(
    client: FlaskClient,
    owner: Login,
    data_dir: Path,
    sandbox: FakeSandbox,
    timeout: int,
    sandbox_timeout: int,
) -> None:
    status, job = _verify(client, owner, gates=["execute"], timeoutSeconds=timeout)

    assert status == 202
    _events(client, job["id"])
    assert sandbox.calls[0].limits is not None
    assert sandbox.calls[0].limits.timeout_s == sandbox_timeout


def test_verify_given_no_timeout_uses_60_s(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    _, job = _verify(client, owner, gates=["execute"])

    _events(client, job["id"])
    assert sandbox.calls[0].limits is not None
    assert sandbox.calls[0].limits.timeout_s == 65


@pytest.mark.parametrize("timeout", [1, 900])
def test_verified_given_a_timeout_at_the_bounds_returns_202(
    client: FlaskClient, owner: Login, data_dir: Path, timeout: int
) -> None:
    status, _ = _verified(client, owner, timeoutSeconds=timeout)

    assert status == 202


@pytest.mark.parametrize("timeout", [0, 901])
def test_verify_and_verified_given_a_timeout_out_of_bounds_return_422(
    client: FlaskClient, owner: Login, data_dir: Path, timeout: int
) -> None:
    verify, _ = _verify(client, owner, timeoutSeconds=timeout)
    verified, _ = _verified(client, owner, timeoutSeconds=timeout)

    assert (verify, verified) == (422, 422)


# --- cancel --------------------------------------------------------------------


def _cancel(client: FlaskClient, owner: Login, job_id: object) -> int:
    response = client.post(f"/api/lab/jobs/{job_id}/cancel", headers=owner.headers)
    return response.status_code


def _wait_for_call(sandbox: FakeSandbox) -> None:
    deadline = time.monotonic() + 10
    while not sandbox.calls and time.monotonic() < deadline:
        time.sleep(0.02)


def _handler_ended(app: Flask, job_id: object, within_s: float = 3.0) -> bool:
    runner = app.extensions["jobs_runner"]
    deadline = time.monotonic() + within_s
    while runner.is_active(uuid.UUID(str(job_id))):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.02)
    return True


def test_verify_given_a_cancel_during_execute_ends_cancelled_and_stops_the_run(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.hold = HOLD
    _, job = _verify(client, owner, gates=["execute"], timeoutSeconds=900)
    _wait_for_call(sandbox)

    cancelled_at = time.monotonic()

    assert _cancel(client, owner, job["id"]) == 202
    assert _handler_ended(app, job["id"])
    assert time.monotonic() - cancelled_at < 3  # not the 10 s the fake holds
    events = _events(client, job["id"])
    assert events[-1][0] == "error"
    assert events[-1][1]["code"] == "job_cancelled"
    assert not any("done" in line for line in _log_lines(events))
    assert sandbox.calls[0].should_cancel is not None
    assert not HOLD.is_set()  # the run ended through the cancel, not the release


def test_verified_given_a_cancel_during_the_gates_stops_the_retry_loop(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.hold = HOLD
    _, job = _verified(client, owner, gates=["execute"], maxAttempts=5)
    _wait_for_call(sandbox)

    cancelled_at = time.monotonic()

    assert _cancel(client, owner, job["id"]) == 202
    assert _handler_ended(app, job["id"])
    assert time.monotonic() - cancelled_at < 3  # not the 10 s the fake holds
    events = _events(client, job["id"])

    assert events[-1][0] == "error"
    assert events[-1][1]["code"] == "job_cancelled"
    assert len(REQUESTS) == 1
    assert len(sandbox.calls) == 1


@pytest.mark.parametrize(
    "extra",
    [
        {"maxAttempts": 0},
        {"maxAttempts": 6},
        {"temperatureStart": 1.1},
        {"temperatureStep": 0.01},
        {"temperatureStep": 0.6},
        {"timeoutSeconds": 901},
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


# --- hostile gate output: every streamed line is valid JSON under 16000 -----------

HOSTILE_OUTPUT = {
    "ctrl": chr(1) * 4000,
    # what 4000 bytes of invalid UTF-8 become once the sandbox decodes them
    "invalid_utf8": (b"\xff" * 4000).decode("utf-8", errors="replace"),
}


def _assert_lines_fit(events: list[tuple[str, dict[str, object]]]) -> None:
    lines = [str(data["line"]) for name, data in events if name == "log"]
    assert lines
    for line in lines:
        assert len(line) < 16000
        json.loads(line)


@pytest.mark.parametrize("output", HOSTILE_OUTPUT.values(), ids=HOSTILE_OUTPUT.keys())
def test_verify_given_hostile_output_streams_valid_json_lines(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox, output: str
) -> None:
    sandbox.results["python"] = SandboxResult(1, output, output, False, False)

    _, job = _verify(client, owner, gates=["syntax", "execute"])

    _assert_lines_fit(_events(client, job["id"]))


@pytest.mark.parametrize("output", HOSTILE_OUTPUT.values(), ids=HOSTILE_OUTPUT.keys())
def test_verified_given_hostile_output_streams_valid_json_lines(
    client: FlaskClient, owner: Login, data_dir: Path, sandbox: FakeSandbox, output: str
) -> None:
    sandbox.results["python"] = SandboxResult(1, output, output, False, False)

    _, job = _verified(client, owner, gates=["syntax", "execute"], maxAttempts=2)

    _assert_lines_fit(_events(client, job["id"]))


# --- global cap: 4 live sandbox jobs of all users ------------------------------------


def test_verify_given_four_live_sandbox_jobs_of_four_users_refuses_the_fifth(
    client: FlaskClient, login: LoginFactory, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.hold = HOLD
    statuses = [_verify(client, login(), gates=["execute"])[0] for _ in range(4)]

    status, body = _verify(client, login(), gates=["lint"])

    assert statuses == [202, 202, 202, 202]
    assert status == 409
    assert _code(body) == "sandbox_busy"


def test_verified_given_four_live_sandbox_jobs_refuses_a_sandbox_generation(
    client: FlaskClient, login: LoginFactory, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.hold = HOLD
    for _ in range(3):
        _verify(client, login(), gates=["execute"])
    fourth, _ = _verified(client, login(), gates=["execute"])

    status, body = _verified(client, login(), gates=["execute"])

    assert fourth == 202
    assert status == 409
    assert _code(body) == "sandbox_busy"


def test_verify_given_four_live_sandbox_jobs_accepts_a_syntax_only_job(
    client: FlaskClient, login: LoginFactory, data_dir: Path, sandbox: FakeSandbox
) -> None:
    sandbox.hold = HOLD
    for _ in range(4):
        _verify(client, login(), gates=["execute"])

    status, _ = _verify(client, login(), gates=["syntax"])

    assert status == 202


def test_verify_given_syntax_only_jobs_do_not_take_sandbox_slots(
    app: Flask, client: FlaskClient, login: LoginFactory, data_dir: Path
) -> None:
    def hold(ctx: JobContext) -> None:
        HOLD.wait(10)

    runner = app.extensions["jobs_runner"]
    for _ in range(4):
        user = login()

        async def queue(owner_id: uuid.UUID = user.user_id) -> None:
            async with sessionmaker_of(app)() as session:
                await service.queue_verification(
                    session, runner, owner_id, None, hold, uses_sandbox=False
                )

        run(queue())

    status, _ = _verify(client, login(), gates=["execute"])

    assert status == 202


def test_verify_given_a_finished_sandbox_job_frees_its_global_slot(
    client: FlaskClient, login: LoginFactory, data_dir: Path, sandbox: FakeSandbox
) -> None:
    _, done = _verify(client, login(), gates=["execute"])
    _events(client, done["id"])
    time.sleep(0.2)  # the runner frees the slot right after the final status
    sandbox.hold = HOLD
    for _ in range(3):
        _verify(client, login(), gates=["execute"])

    status, _ = _verify(client, login(), gates=["execute"])

    assert status == 202


# --- the lock: 20 parallel requests never pass a limit --------------------------


def _parallel(attempt: object, count: int = 20) -> list[str]:
    outcomes: list[str] = []
    lock = threading.Lock()

    def one(index: int) -> None:
        try:
            run(attempt(index))  # type: ignore[operator]
            result = "ok"
        except DomainError as error:
            result = error.code
        with lock:
            outcomes.append(result)

    threads = [threading.Thread(target=one, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    return outcomes


def _hold(ctx: JobContext) -> None:
    HOLD.wait(10)


def test_queue_verification_given_20_parallel_requests_of_one_user_creates_2(
    app: Flask, owner: Login, data_dir: Path
) -> None:
    runner = app.extensions["jobs_runner"]

    async def attempt(_index: int) -> None:
        async with sessionmaker_of(app)() as session:
            await service.queue_verification(
                session, runner, owner.user_id, None, _hold, uses_sandbox=False
            )

    outcomes = _parallel(attempt)

    assert outcomes.count("ok") == 2
    assert outcomes.count("verification_running") == 18


def test_queue_verified_generation_given_20_parallel_requests_creates_2(
    app: Flask, owner: Login, data_dir: Path
) -> None:
    runner = app.extensions["jobs_runner"]

    async def attempt(_index: int) -> None:
        async with sessionmaker_of(app)() as session:
            await service.queue_verified_generation(
                session, runner, owner.user_id, None, _hold, uses_sandbox=False
            )

    outcomes = _parallel(attempt)

    assert outcomes.count("ok") == 2
    assert outcomes.count("generation_running") == 18


def test_queue_given_20_parallel_sandbox_requests_of_10_users_creates_4(
    app: Flask, owner: Login, data_dir: Path
) -> None:
    runner = app.extensions["jobs_runner"]
    users = [
        create_user(app, f"{uuid.uuid4().hex[:12]}@example.com", "x" * 12)
        for _ in range(10)
    ]

    async def attempt(index: int) -> None:
        async with sessionmaker_of(app)() as session:
            await service.queue_verification(
                session, runner, users[index % 10], None, _hold, uses_sandbox=True
            )

    outcomes = _parallel(attempt)

    assert outcomes.count("ok") == 4
    assert outcomes.count("sandbox_busy") == 16
