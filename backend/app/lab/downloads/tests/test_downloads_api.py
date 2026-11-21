"""P1.6 endpoints: start a download job, read its result."""

import hashlib
import io
import threading
import time
import uuid
from pathlib import Path
from typing import IO

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.lab.hf_connector.client import JsonObject
from app.lab.hf_connector.errors import HubAccessError
from conftest import Login, LoginFactory

DATA = b"weights" * 100
SHA = hashlib.sha256(DATA).hexdigest()
LOCAL_MACHINE_ID = "00000000-0000-0000-0000-000000000001"
URL = "/api/lab/models/downloads"


class FakeHub:
    def __init__(
        self,
        sha: str | None = SHA,
        error: Exception | None = None,
        gate: threading.Event | None = None,
    ) -> None:
        lfs: JsonObject = {"size": len(DATA)}
        if sha is not None:
            lfs["sha256"] = sha
        self.info: JsonObject = {
            "gated": False,
            "siblings": [
                {"rfilename": "model.gguf", "size": len(DATA), "lfs": lfs},
                {"rfilename": "README.md", "size": 10},
            ],
        }
        self.error, self.gate = error, gate

    def model_info(self, model_id: str) -> JsonObject:
        if self.error:
            raise self.error
        return self.info

    def get_json_file(self, model_id: str, filename: str) -> JsonObject | None:
        return None

    def open_file(self, model_id: str, file_name: str) -> IO[bytes]:
        if self.gate is not None:
            self.gate.wait(5)
        return io.BytesIO(DATA)


@pytest.fixture
def data_dir(app: Flask, tmp_path: Path) -> Path:
    app.extensions["lab_data_dir"] = tmp_path
    return tmp_path


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


def _start(
    client: FlaskClient, owner: Login, **body: object
) -> tuple[int, dict[str, object]]:
    payload = {"modelId": "org/name", "fileName": "model.gguf", **body}
    response = client.post(URL, json=payload, headers=owner.headers)
    return response.status_code, response.get_json()


def _wait_final(client: FlaskClient, job_id: str) -> dict[str, object]:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        body: dict[str, object] = client.get(f"{URL}/{job_id}").get_json()
        if body["status"] in ("succeeded", "failed", "cancelled"):
            return body
        time.sleep(0.05)
    raise AssertionError("download did not finish")


def test_start_download_given_valid_body_returns_202_and_the_file_is_verified(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FakeHub()

    status, job = _start(client, owner)

    assert status == 202
    assert job["kind"] == "model_download"
    assert job["machineId"] == LOCAL_MACHINE_ID
    result = _wait_final(client, str(job["id"]))
    assert result == {
        "id": job["id"],
        "modelId": "org/name",
        "fileName": "model.gguf",
        "kind": "file",
        "sizeBytes": len(DATA),
        "sha256": SHA,
        "status": "succeeded",
    }
    assert (data_dir / "models" / "org" / "name" / "model.gguf").read_bytes() == DATA


def test_start_download_given_a_bad_hub_hash_fails_and_leaves_no_file(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FakeHub(sha="f" * 64)

    _, job = _start(client, owner)

    result = _wait_final(client, str(job["id"]))
    assert result["status"] == "failed"
    assert result["sha256"] is None
    assert not [p for p in (data_dir / "models").rglob("*") if p.is_file()]


def test_start_download_given_no_hub_hash_returns_422_hash_unavailable(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FakeHub(sha=None)

    status, body = _start(client, owner)

    assert status == 422
    assert body["detail"]["code"] == "hash_unavailable"  # type: ignore[index]


def test_start_download_given_a_file_the_model_lacks_returns_404(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FakeHub()

    for name in ("nope.gguf", "README.md", "../../x.gguf"):
        status, body = _start(client, owner, fileName=name)
        assert status == 404
        assert body["detail"]["code"] == "weight_file_not_found"  # type: ignore[index]


def test_start_download_given_unknown_machine_returns_404(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FakeHub()

    status, body = _start(client, owner, machineId=str(uuid.uuid4()))

    assert status == 404
    assert body["detail"]["code"] == "machine_not_found"  # type: ignore[index]


def test_start_download_given_gated_model_without_access_returns_502(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FakeHub(error=HubAccessError(403))

    status, body = _start(client, owner)

    assert status == 502
    assert body["detail"]["code"] == "hub_access_denied"  # type: ignore[index]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"modelId": "nope", "fileName": "model.gguf"},
        {"modelId": "org/name"},
        {"modelId": "org/name", "fileName": "model.gguf", "extra": 1},
    ],
)
def test_start_download_given_invalid_body_returns_422(
    app: Flask,
    client: FlaskClient,
    owner: Login,
    data_dir: Path,
    payload: dict[str, object],
) -> None:
    app.extensions["lab_hub_client"] = FakeHub()

    assert client.post(URL, json=payload, headers=owner.headers).status_code == 422


def test_start_download_given_the_same_file_already_running_returns_409(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    gate = threading.Event()
    app.extensions["lab_hub_client"] = FakeHub(gate=gate)
    try:
        status, first = _start(client, owner)
        assert status == 202

        status, body = _start(client, owner)

        assert status == 409
        assert body["detail"]["code"] == "download_already_running"  # type: ignore[index]
    finally:
        gate.set()
    assert _wait_final(client, str(first["id"]))["status"] == "succeeded"


def test_start_download_given_no_session_returns_401(client: FlaskClient) -> None:
    response = client.post(URL, json={"modelId": "org/name", "fileName": "m.gguf"})

    assert response.status_code == 401


def test_start_download_given_no_csrf_token_returns_403(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FakeHub()

    response = client.post(URL, json={"modelId": "org/name", "fileName": "model.gguf"})

    assert response.status_code == 403


def test_get_download_given_unknown_id_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    response = client.get(f"{URL}/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "download_not_found"


def test_get_download_given_another_users_job_returns_404(
    app: Flask,
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,
) -> None:
    app.extensions["lab_hub_client"] = FakeHub()
    first = login()
    _, job = _start(client, first)
    _wait_final(client, str(job["id"]))
    login()  # a second user takes over the same client

    response = client.get(f"{URL}/{job['id']}")

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "download_not_found"


def test_get_download_given_no_session_returns_401(client: FlaskClient) -> None:
    assert client.get(f"{URL}/{uuid.uuid4()}").status_code == 401


def test_get_download_given_malformed_id_returns_422(
    client: FlaskClient, owner: Login
) -> None:
    assert client.get(f"{URL}/not-a-uuid").status_code == 422


def test_start_download_given_the_previous_job_was_cancelled_while_queued_returns_202(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    gate = threading.Event()
    app.extensions["lab_hub_client"] = FakeHub(gate=gate)
    try:
        _, first = _start(client, owner)
        # A queued job cancelled before a worker takes it never runs its handler.
        runner = app.extensions["jobs_runner"]
        runner._active.discard(uuid.UUID(str(first["id"])))  # worker gone
        status, _ = _start(client, owner)
    finally:
        gate.set()

    assert status == 202


def test_list_downloads_given_no_download_returns_an_empty_page(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    response = client.get(URL)

    assert response.status_code == 200
    assert response.get_json() == {"items": [], "total": 0}


def test_list_downloads_given_finished_downloads_returns_them_page_by_page(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FakeHub()
    ids = []
    for _ in range(2):
        _, job = _start(client, owner)
        _wait_final(client, str(job["id"]))
        ids.append(job["id"])

    page = client.get(f"{URL}?limit=1&offset=0").get_json()
    rest = client.get(f"{URL}?limit=1&offset=1").get_json()

    assert page["total"] == rest["total"] == 2
    assert [page["items"][0]["id"], rest["items"][0]["id"]] == ids[::-1]  # newest first
    assert page["items"][0] == {
        "id": ids[1],
        "modelId": "org/name",
        "fileName": "model.gguf",
        "kind": "file",
        "sizeBytes": len(DATA),
        "sha256": SHA,
        "status": "succeeded",
    }


def test_list_downloads_given_a_failed_download_leaves_it_out(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FakeHub(sha="f" * 64)
    _, job = _start(client, owner)
    assert _wait_final(client, str(job["id"]))["status"] == "failed"

    assert client.get(URL).get_json() == {"items": [], "total": 0}


def test_list_downloads_given_another_users_downloads_returns_none_of_them(
    app: Flask,
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,
) -> None:
    app.extensions["lab_hub_client"] = FakeHub()
    _, job = _start(client, login())
    _wait_final(client, str(job["id"]))
    login()  # a second user takes over the same client

    assert client.get(URL).get_json() == {"items": [], "total": 0}


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1", "limit=abc"])
def test_list_downloads_given_invalid_paging_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path, query: str
) -> None:
    assert client.get(f"{URL}?{query}").status_code == 422


def test_list_downloads_given_no_session_returns_401(client: FlaskClient) -> None:
    assert client.get(URL).status_code == 401
