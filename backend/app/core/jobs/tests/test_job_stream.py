import json
import uuid
from collections.abc import Iterator

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import update
from werkzeug.test import TestResponse

from app.core.jobs import router
from app.core.jobs.models import Job
from conftest import (
    ALLOWED_ORIGIN,
    Login,
    LoginFactory,
    create_user,
    run,
    sessionmaker_of,
)


def _stream_url(job_id: uuid.UUID | str) -> str:
    return f"/api/lab/jobs/{job_id}/stream"


def _add_job(app: Flask, owner_id: uuid.UUID, **fields: object) -> uuid.UUID:
    async def _add() -> uuid.UUID:
        async with sessionmaker_of(app)() as session:
            job = Job(owner_id=owner_id, **fields)
            session.add(job)
            await session.commit()
            return job.id

    return run(_add())


def _set_job(app: Flask, job_id: uuid.UUID, **fields: object) -> None:
    async def _set() -> None:
        async with sessionmaker_of(app)() as session:
            await session.execute(update(Job).where(Job.id == job_id).values(**fields))
            await session.commit()

    run(_set())


def _events(response: TestResponse) -> list[tuple[str, dict[str, object]]]:
    """Parse an SSE body into (event name, JSON data) pairs."""
    events = []
    for block in response.get_data(as_text=True).strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


@pytest.fixture
def reader(login: LoginFactory) -> Login:
    return login()


# --- guard order: 401, 422, 404 ----------------------------------------


def test_stream_given_no_session_returns_401_json(client: FlaskClient) -> None:
    response = client.get(_stream_url(uuid.uuid4()))
    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


def test_stream_given_no_session_and_bad_id_returns_401_before_422(
    client: FlaskClient,
) -> None:
    assert client.get(_stream_url("not-a-uuid")).status_code == 401


def test_stream_given_non_uuid_id_returns_422(
    client: FlaskClient, reader: Login
) -> None:
    response = client.get(_stream_url("not-a-uuid"))
    assert response.status_code == 422
    assert response.get_json()["detail"][0]["loc"] == ["path", "jobId"]


def test_stream_given_unknown_job_returns_404(
    client: FlaskClient, reader: Login
) -> None:
    response = client.get(_stream_url(uuid.uuid4()))
    assert response.status_code == 404
    assert response.get_json()["detail"] == {
        "code": "job_not_found",
        "message": "Job not found",
    }


def test_stream_given_other_users_job_returns_404(
    app: Flask, client: FlaskClient, reader: Login
) -> None:
    other = create_user(app, "other@example.com", "x" * 12)
    job_id = _add_job(app, other, status="running", progress=10)
    response = client.get(_stream_url(job_id))
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "job_not_found"


# --- events ------------------------------------------------------------------


def test_stream_given_succeeded_job_sends_status_then_done_and_closes(
    app: Flask, client: FlaskClient, reader: Login
) -> None:
    job_id = _add_job(
        app, reader.user_id, status="succeeded", progress=100, message="All good"
    )
    response = client.get(_stream_url(job_id))
    assert response.status_code == 200
    assert response.mimetype == "text/event-stream"
    assert _events(response) == [
        (
            "status",
            {
                "status": "succeeded",
                "progress": 100,
                "message": "All good",
                "bytesPerSecond": None,
                "etaSeconds": None,
            },
        ),
        ("done", {"status": "succeeded", "progress": 100, "message": "All good"}),
    ]


def test_stream_given_failed_job_sends_status_then_error_with_code(
    app: Flask, client: FlaskClient, reader: Login
) -> None:
    job_id = _add_job(
        app,
        reader.user_id,
        status="failed",
        progress=40,
        message="Out of GPU memory",
        error_code="out_of_memory",
    )
    assert _events(client.get(_stream_url(job_id))) == [
        (
            "status",
            {
                "status": "failed",
                "progress": 40,
                "message": "Out of GPU memory",
                "bytesPerSecond": None,
                "etaSeconds": None,
            },
        ),
        (
            "error",
            {
                "status": "failed",
                "code": "out_of_memory",
                "message": "Out of GPU memory",
            },
        ),
    ]


def test_stream_given_failed_job_without_details_sends_default_error(
    app: Flask, client: FlaskClient, reader: Login
) -> None:
    job_id = _add_job(app, reader.user_id, status="failed", progress=0)
    assert _events(client.get(_stream_url(job_id)))[-1] == (
        "error",
        {"status": "failed", "code": "job_failed", "message": "The job failed"},
    )


def test_stream_given_running_job_sends_each_change_until_done(
    app: Flask,
    client: FlaskClient,
    reader: Login,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job_id = _add_job(app, reader.user_id, status="queued", progress=0)
    steps: Iterator[dict[str, object]] = iter(
        [
            {"status": "running", "progress": 50, "message": "Halfway"},
            {},  # nothing changed between two polls: no duplicate event
            {"status": "succeeded", "progress": 100, "message": None},
        ]
    )

    def _advance(_seconds: float) -> None:
        fields = next(steps)
        if fields:
            _set_job(app, job_id, **fields)

    monkeypatch.setattr(router, "sleep", _advance)
    events = _events(client.get(_stream_url(job_id)))
    assert events == [
        (
            "status",
            {
                "status": "queued",
                "progress": 0,
                "message": None,
                "bytesPerSecond": None,
                "etaSeconds": None,
            },
        ),
        (
            "status",
            {
                "status": "running",
                "progress": 50,
                "message": "Halfway",
                "bytesPerSecond": None,
                "etaSeconds": None,
            },
        ),
        (
            "status",
            {
                "status": "succeeded",
                "progress": 100,
                "message": None,
                "bytesPerSecond": None,
                "etaSeconds": None,
            },
        ),
        ("done", {"status": "succeeded", "progress": 100, "message": None}),
    ]


def test_stream_given_job_deleted_while_streaming_sends_error_and_closes(
    app: Flask,
    client: FlaskClient,
    reader: Login,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job_id = _add_job(app, reader.user_id, status="running", progress=5)

    async def _delete() -> None:
        async with sessionmaker_of(app)() as session:
            await session.delete(await session.get(Job, job_id))
            await session.commit()

    monkeypatch.setattr(router, "sleep", lambda _seconds: run(_delete()))
    assert _events(client.get(_stream_url(job_id)))[-1] == (
        "error",
        {"status": "failed", "code": "job_not_found", "message": "Job not found"},
    )


# --- CORS ----------------------------------------------------------------------


def test_stream_given_allowed_origin_sets_credentialed_cors_headers(
    app: Flask, client: FlaskClient, reader: Login
) -> None:
    job_id = _add_job(app, reader.user_id, status="succeeded", progress=100)
    response = client.get(_stream_url(job_id), headers={"Origin": ALLOWED_ORIGIN})
    assert response.headers["Access-Control-Allow-Origin"] == ALLOWED_ORIGIN
    assert response.headers["Access-Control-Allow-Credentials"] == "true"
    assert "Origin" in response.headers["Vary"]


@pytest.mark.parametrize("status", [401, 404, 422])
def test_stream_errors_given_allowed_origin_carry_cors_headers(
    client: FlaskClient, login: LoginFactory, status: int
) -> None:
    if status != 401:
        login()
    job_id = "not-a-uuid" if status == 422 else str(uuid.uuid4())
    response = client.get(_stream_url(job_id), headers={"Origin": ALLOWED_ORIGIN})
    assert response.status_code == status
    assert response.headers["Access-Control-Allow-Origin"] == ALLOWED_ORIGIN
    assert response.headers["Access-Control-Allow-Credentials"] == "true"


@pytest.mark.parametrize("origin", ["https://evil.example", "null"])
def test_stream_given_other_origin_sends_no_cors_headers(
    client: FlaskClient, origin: str
) -> None:
    response = client.get(_stream_url(uuid.uuid4()), headers={"Origin": origin})
    assert "Access-Control-Allow-Origin" not in response.headers
    assert "Access-Control-Allow-Credentials" not in response.headers


def test_stream_given_a_very_slow_download_keeps_an_eta_beyond_32_bits(
    app: Flask, client: FlaskClient, reader: Login
) -> None:
    job_id = _add_job(
        app,
        reader.user_id,
        status="succeeded",
        progress=100,
        bytes_per_second=40,
        eta_seconds=3_000_000_000,
    )

    status = _events(client.get(_stream_url(job_id)))[0][1]

    assert status["bytesPerSecond"] == 40
    assert status["etaSeconds"] == 3_000_000_000
