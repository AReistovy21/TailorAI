"""P1.11: HTTP layer of the engine manager (catalog, install, import, start, stop)."""

import time
from dataclasses import replace
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.lab.engines.manager.tests.engine_manager_fakes import (
    SHA_ZERO,
    docker_entry,
    github_entry,
)
from app.lab.engines.manager.tests.test_manager import ARCHIVE, SHA, Rig  # noqa: F401
from conftest import Login, LoginFactory

BASE = "/api/lab/engine-manager"
MODEL_FILE = "org/name/m.gguf"
TEMPLATE = (
    "--model",
    "{model_path}",
    "--port",
    "{port}",
    "-ngl",
    "{gpu_layers}",
    "-c",
    "{ctx_size}",
)


def _rig(app: Flask, tmp_path: Path, sha: str = SHA) -> Rig:
    entry = replace(github_entry(sha), launch_args_template=TEMPLATE)
    rig = Rig(tmp_path, [entry, docker_entry()])
    model = rig.models / "org" / "name" / "m.gguf"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"x")
    app.extensions["lab_data_dir"] = tmp_path
    app.extensions["lab_engine_manager"] = rig.manager
    return rig


@pytest.fixture
def rig(app: Flask, tmp_path: Path) -> Rig:
    return _rig(app, tmp_path)


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


def _final_stream(client: FlaskClient, job_id: str) -> str:
    deadline = time.monotonic() + 10
    stream = ""
    while "event: done" not in stream and "event: error" not in stream:
        assert time.monotonic() < deadline, "job did not finish"
        stream = client.get(f"/api/lab/jobs/{job_id}/stream").get_data(as_text=True)
        time.sleep(0.05)
    return stream


def _install(client: FlaskClient, owner: Login) -> None:
    job = client.post(
        f"{BASE}/installs", json={"engineId": "llama.cpp"}, headers=owner.headers
    ).get_json()
    assert "event: done" in _final_stream(client, job["id"])


def _start(client: FlaskClient, owner: Login, **body: object) -> object:
    payload = {"engineId": "llama.cpp", "modelFile": MODEL_FILE, **body}
    return client.post(f"{BASE}/sessions", json=payload, headers=owner.headers)


def test_every_route_given_no_session_returns_401(client: FlaskClient) -> None:
    assert client.get(f"{BASE}/catalog").status_code == 401
    assert client.get(f"{BASE}/installed").status_code == 401
    assert client.get(f"{BASE}/sessions").status_code == 401


def test_catalog_lists_entries_and_whether_each_is_installed(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    before = client.get(f"{BASE}/catalog").get_json()
    _install(client, owner)
    after = client.get(f"{BASE}/catalog").get_json()

    assert before["total"] == 2
    entry = next(i for i in before["items"] if i["id"] == "llama.cpp")
    assert entry["provider"] == "github"
    assert entry["supportedFormats"] == ["gguf"]
    assert entry["installed"] is False
    assert next(i for i in after["items"] if i["id"] == "llama.cpp")["installed"]


def test_install_returns_202_and_the_job_ends_with_the_engine_listed(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    response = client.post(
        f"{BASE}/installs", json={"engineId": "llama.cpp"}, headers=owner.headers
    )

    assert response.status_code == 202
    assert response.get_json()["kind"] == "engine_install"
    assert "event: done" in _final_stream(client, response.get_json()["id"])
    installed = client.get(f"{BASE}/installed").get_json()
    assert [e["id"] for e in installed["items"]] == ["llama.cpp"]
    assert installed["items"][0]["supportedFormats"] == ["gguf"]


def test_install_given_an_id_not_in_the_catalog_returns_404(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    response = client.post(
        f"{BASE}/installs", json={"engineId": "nope"}, headers=owner.headers
    )

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "engine_not_in_catalog"


def test_install_given_a_bad_checksum_ends_the_job_with_a_code(
    app: Flask, client: FlaskClient, owner: Login, tmp_path: Path
) -> None:
    _rig(app, tmp_path, SHA_ZERO)

    job = client.post(
        f"{BASE}/installs", json={"engineId": "llama.cpp"}, headers=owner.headers
    ).get_json()

    stream = _final_stream(client, job["id"])
    assert "event: error" in stream
    assert "checksum_mismatch" in stream
    assert client.get(f"{BASE}/installed").get_json()["total"] == 0


def test_install_given_an_engine_already_installed_ends_the_job_with_a_code(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    _install(client, owner)

    job = client.post(
        f"{BASE}/installs", json={"engineId": "llama.cpp"}, headers=owner.headers
    ).get_json()

    assert "engine_already_installed" in _final_stream(client, job["id"])


def test_import_local_registers_the_binary_and_returns_201(
    client: FlaskClient, owner: Login, rig: Rig, tmp_path: Path
) -> None:
    binary = rig.local / "my-server"
    binary.write_bytes(b"binary")
    binary.chmod(0o755)
    body = {
        "binaryPath": str(binary),
        "name": "My Server",
        "supportedFormats": ["gguf"],
        "presetType": "llama_cpp",
    }

    response = client.post(f"{BASE}/local", json=body, headers=owner.headers)

    assert response.status_code == 201
    assert response.get_json()["id"] == "local-my-server"
    assert response.get_json()["provider"] == "local"
    ids = [e["id"] for e in client.get(f"{BASE}/installed").get_json()["items"]]
    assert ids == ["local-my-server"]


def test_import_local_given_a_relative_path_returns_422(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    body = {
        "binaryPath": "bin/server",
        "name": "x",
        "supportedFormats": ["gguf"],
        "presetType": "llama_cpp",
    }

    response = client.post(f"{BASE}/local", json=body, headers=owner.headers)

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_local_engine"


def test_import_local_given_a_file_outside_the_local_folder_returns_422(
    client: FlaskClient, owner: Login, rig: Rig, tmp_path: Path
) -> None:
    outside = tmp_path / "id_rsa"
    outside.write_bytes(b"secret")
    body = {
        "binaryPath": str(outside),
        "name": "x",
        "supportedFormats": ["gguf"],
        "presetType": "custom",
        "customArgs": ["-c", "{port}"],
    }

    response = client.post(f"{BASE}/local", json=body, headers=owner.headers)

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_local_engine"


def test_import_local_given_an_unknown_preset_returns_the_validation_shape(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    body = {
        "binaryPath": "/x",
        "name": "x",
        "supportedFormats": ["gguf"],
        "presetType": "soap",
    }

    response = client.post(f"{BASE}/local", json=body, headers=owner.headers)

    assert response.status_code == 422
    assert isinstance(response.get_json()["detail"], list)


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("post", "/installs", {"engineId": "llama.cpp"}),
        ("post", "/local", {"name": "x"}),
        ("post", "/sessions", {"engineId": "llama.cpp", "modelFile": MODEL_FILE}),
        ("delete", "/sessions/00000000-0000-0000-0000-0000000000aa", None),
    ],
)
def test_every_write_route_given_no_csrf_token_returns_403(
    client: FlaskClient,
    owner: Login,
    rig: Rig,
    method: str,
    path: str,
    body: dict[str, object] | None,
) -> None:
    response = getattr(client, method)(f"{BASE}{path}", json=body)

    assert response.status_code == 403


def test_start_given_a_model_symlinked_out_of_the_models_folder_returns_422(
    client: FlaskClient, owner: Login, rig: Rig, tmp_path: Path
) -> None:
    _install(client, owner)
    secret = tmp_path / "secret.gguf"
    secret.write_bytes(b"x")
    link = rig.models / "org" / "name" / "link.gguf"
    try:
        link.symlink_to(secret)
    except OSError:
        pytest.skip("symlinks need a privilege on this machine")

    response = _start(client, owner, modelFile="org/name/link.gguf")

    assert response.status_code == 422  # type: ignore[attr-defined]
    assert response.get_json()["detail"]["code"] == "invalid_model_file"  # type: ignore[attr-defined]
    assert rig.processes == []


def test_import_local_given_a_malformed_body_returns_422(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    response = client.post(f"{BASE}/local", json={"name": "x"}, headers=owner.headers)

    assert response.status_code == 422


def test_installed_given_a_model_format_lists_only_the_compatible_engines(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    _install(client, owner)

    gguf = client.get(f"{BASE}/installed?modelFormat=gguf").get_json()
    other = client.get(f"{BASE}/installed?modelFormat=safetensors").get_json()

    assert gguf["total"] == 1
    assert other == {"items": [], "total": 0}


def test_start_returns_202_and_the_session_is_listed_with_its_url(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    _install(client, owner)

    response = _start(client, owner, gpuLayers=10, contextSize=2048)

    assert response.status_code == 202  # type: ignore[attr-defined]
    job = response.get_json()  # type: ignore[attr-defined]
    assert job["kind"] == "engine_start"
    assert "event: done" in _final_stream(client, job["id"])
    sessions = client.get(f"{BASE}/sessions").get_json()
    assert sessions["total"] == 1
    assert sessions["items"][0]["engineId"] == "llama.cpp"
    assert sessions["items"][0]["baseUrl"] == "http://127.0.0.1:9001/v1"
    assert "10" in rig.processes[0].argv
    assert "2048" in rig.processes[0].argv


def test_start_given_an_engine_not_installed_returns_404(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    response = _start(client, owner)

    assert response.status_code == 404  # type: ignore[attr-defined]
    assert response.get_json()["detail"]["code"] == "engine_not_found"  # type: ignore[attr-defined]


def test_start_given_a_missing_model_returns_404(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    _install(client, owner)

    response = _start(client, owner, modelFile="org/name/other.gguf")

    assert response.status_code == 404  # type: ignore[attr-defined]
    assert response.get_json()["detail"]["code"] == "model_file_not_found"  # type: ignore[attr-defined]


def test_start_given_a_path_that_leaves_the_models_folder_returns_422(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    _install(client, owner)

    response = _start(client, owner, modelFile="org/name/../../../x.gguf")

    assert response.status_code == 422  # type: ignore[attr-defined]


def test_start_given_a_health_failure_ends_the_job_with_a_code(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    from app.lab.engines.manager.errors import EngineStartError

    _install(client, owner)
    rig.health_error = EngineStartError()

    job = _start(client, owner).get_json()  # type: ignore[attr-defined]

    stream = _final_stream(client, job["id"])
    assert "engine_start_failed" in stream
    assert client.get(f"{BASE}/sessions").get_json()["total"] == 0


def test_stop_returns_204_stops_the_process_and_removes_the_session(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    _install(client, owner)
    job = _start(client, owner).get_json()  # type: ignore[attr-defined]
    _final_stream(client, job["id"])
    session_id = client.get(f"{BASE}/sessions").get_json()["items"][0]["id"]

    response = client.delete(f"{BASE}/sessions/{session_id}", headers=owner.headers)

    assert response.status_code == 204
    assert rig.processes[0].stops == 1
    assert client.get(f"{BASE}/sessions").get_json()["total"] == 0


def test_stop_given_an_unknown_session_returns_404(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    response = client.delete(
        f"{BASE}/sessions/00000000-0000-0000-0000-0000000000aa", headers=owner.headers
    )

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "session_not_found"


def test_stop_given_a_malformed_id_returns_422(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    response = client.delete(f"{BASE}/sessions/not-a-uuid", headers=owner.headers)

    assert response.status_code == 422


def test_start_given_a_model_folder_returns_422_invalid_model_file(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    _install(client, owner)

    response = _start(client, owner, modelFile="org/name")

    assert response.status_code == 422  # type: ignore[attr-defined]
    assert response.get_json()["detail"]["code"] == "invalid_model_file"  # type: ignore[attr-defined]
    assert rig.processes == []
