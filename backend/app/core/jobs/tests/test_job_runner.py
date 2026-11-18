import json
import time
import uuid

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from app.core.jobs import router
from app.core.jobs.runner import JobContext, JobFailure
from conftest import Login, LoginFactory

LOCAL_MACHINE_ID = "00000000-0000-0000-0000-000000000001"


def _echo(ctx: JobContext) -> None:
    ctx.log("one")
    ctx.set_progress(50, "half")
    ctx.log("two")
    ctx.log(f"machine {ctx.machine_id}")


def _fail(ctx: JobContext) -> None:
    ctx.log("about to fail")
    raise JobFailure("disk_full", "No space left")


def _boom(ctx: JobContext) -> None:
    raise RuntimeError("secret path C:\\Users\\someone\\model.gguf")


def _wait_for_cancel(ctx: JobContext) -> None:
    deadline = time.monotonic() + 5
    while not ctx.is_cancelled() and time.monotonic() < deadline:
        time.sleep(0.01)
    ctx.log("saw cancel" if ctx.is_cancelled() else "timed out")


@pytest.fixture(autouse=True)
def handlers(app: Flask, monkeypatch: pytest.MonkeyPatch) -> None:
    app.extensions["lab_job_handlers"] = {
        "echo": _echo,
        "fail": _fail,
        "boom": _boom,
        "wait": _wait_for_cancel,
    }
    monkeypatch.setattr(router, "sleep", lambda _seconds: time.sleep(0.01))


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


def _start(
    client: FlaskClient, owner: Login, body: dict[str, object]
) -> TestResponse:
    return client.post("/api/lab/jobs", json=body, headers=owner.headers)


def _events(client: FlaskClient, job_id: str) -> list[tuple[str, dict[str, object]]]:
    response = client.get(f"/api/lab/jobs/{job_id}/stream")
    assert response.status_code == 200
    events = []
    for block in response.get_data(as_text=True).strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def _run(
    client: FlaskClient, owner: Login, kind: str
) -> list[tuple[str, dict[str, object]]]:
    job_id = _start(client, owner, {"kind": kind}).get_json()["id"]
    return _events(client, job_id)


# --- start --------------------------------------------------------------


def test_start_given_known_kind_returns_202_job_read(
    client: FlaskClient, owner: Login
) -> None:
    response = _start(client, owner, {"kind": "echo"})

    assert response.status_code == 202
    body = response.get_json()
    assert set(body) == {
        "id", "kind", "machineId", "status", "progress", "message", "createdAt"
    }  # fmt: skip
    assert body["kind"] == "echo"
    assert body["machineId"] == LOCAL_MACHINE_ID
    assert body["status"] in {"queued", "running", "succeeded"}
    uuid.UUID(body["id"])


def test_start_given_unknown_kind_returns_422_unknown_job_kind(
    client: FlaskClient, owner: Login
) -> None:
    response = _start(client, owner, {"kind": "nope"})

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "unknown_job_kind"


def test_start_given_missing_kind_returns_422_validation_list(
    client: FlaskClient, owner: Login
) -> None:
    response = _start(client, owner, {})

    assert response.status_code == 422
    assert isinstance(response.get_json()["detail"], list)


def test_start_given_unknown_machine_returns_404_machine_not_found(
    client: FlaskClient, owner: Login
) -> None:
    response = _start(client, owner, {"kind": "echo", "machineId": str(uuid.uuid4())})

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "machine_not_found"


def test_start_given_no_session_returns_401(client: FlaskClient) -> None:
    response = client.post("/api/lab/jobs", json={"kind": "echo"})

    assert response.status_code == 401


def test_start_given_missing_csrf_token_returns_403(
    client: FlaskClient, owner: Login
) -> None:
    response = client.post("/api/lab/jobs", json={"kind": "echo"})

    assert response.status_code == 403


# --- run and stream ------------------------------------------------------


def test_stream_given_echo_job_emits_logs_in_order_then_done_last(
    client: FlaskClient, owner: Login
) -> None:
    events = _run(client, owner, "echo")

    logs = [data for name, data in events if name == "log"]
    assert logs == [
        {"seq": 0, "line": "one"},
        {"seq": 1, "line": "two"},
        {"seq": 2, "line": f"machine {LOCAL_MACHINE_ID}"},
    ]
    names = [name for name, _ in events]
    assert names[-1] == "done"
    assert names.count("done") == 1
    assert events[-1][1]["progress"] == 100
    assert max(i for i, name in enumerate(names) if name == "log") < len(names) - 1


def test_stream_given_finished_job_replays_all_logs_on_a_new_connection(
    client: FlaskClient, owner: Login
) -> None:
    job_id = _start(client, owner, {"kind": "echo"}).get_json()["id"]
    first = _events(client, job_id)

    second = _events(client, job_id)

    assert [e for e in second if e[0] == "log"] == [e for e in first if e[0] == "log"]
    assert second[-1][0] == "done"


def test_stream_given_handler_failure_ends_with_its_code_after_its_logs(
    client: FlaskClient, owner: Login
) -> None:
    events = _run(client, owner, "fail")

    assert ("log", {"seq": 0, "line": "about to fail"}) in events
    assert events[-1] == (
        "error",
        {"status": "failed", "code": "disk_full", "message": "No space left"},
    )


def test_stream_given_unexpected_exception_hides_its_text(
    client: FlaskClient, owner: Login
) -> None:
    events = _run(client, owner, "boom")

    name, data = events[-1]
    assert name == "error"
    assert data["code"] == "job_failed"
    assert "secret" not in json.dumps(events)


# --- cancel --------------------------------------------------------------


def test_cancel_given_running_job_returns_202_and_stream_ends_cancelled(
    client: FlaskClient, owner: Login
) -> None:
    job_id = _start(client, owner, {"kind": "wait"}).get_json()["id"]

    response = client.post(f"/api/lab/jobs/{job_id}/cancel", headers=owner.headers)

    assert response.status_code == 202
    assert response.get_json()["status"] == "cancelled"
    events = _events(client, job_id)
    assert events[-1][0] == "error"
    assert events[-1][1]["code"] == "job_cancelled"
    assert ("log", {"seq": 0, "line": "saw cancel"}) in events
    assert all(name != "done" for name, _ in events)


def test_cancel_given_finished_job_returns_409(
    client: FlaskClient, owner: Login
) -> None:
    job_id = _start(client, owner, {"kind": "echo"}).get_json()["id"]
    _events(client, job_id)

    response = client.post(f"/api/lab/jobs/{job_id}/cancel", headers=owner.headers)

    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "job_already_finished"


def test_cancel_given_unknown_job_returns_404(
    client: FlaskClient, owner: Login
) -> None:
    response = client.post(
        f"/api/lab/jobs/{uuid.uuid4()}/cancel", headers=owner.headers
    )

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "job_not_found"


def test_cancel_given_other_users_job_returns_404(
    client: FlaskClient, owner: Login, login: LoginFactory
) -> None:
    job_id = _start(client, owner, {"kind": "wait"}).get_json()["id"]
    other = login()

    response = client.post(f"/api/lab/jobs/{job_id}/cancel", headers=other.headers)

    assert response.status_code == 404
    # the other user's stream cannot see it either
    assert client.get(f"/api/lab/jobs/{job_id}/stream").status_code == 404


def test_cancel_given_invalid_id_returns_422(
    client: FlaskClient, owner: Login
) -> None:
    response = client.post("/api/lab/jobs/not-a-uuid/cancel", headers=owner.headers)

    assert response.status_code == 422


def test_cancel_given_no_session_returns_401(client: FlaskClient) -> None:
    response = client.post(f"/api/lab/jobs/{uuid.uuid4()}/cancel")

    assert response.status_code == 401
