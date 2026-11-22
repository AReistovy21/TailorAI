"""P1.11: import a local engine by uploading its files from the browser."""

import io
import sys
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.lab.engines.manager import uploads
from app.lab.engines.manager.tests.engine_manager_fakes import github_entry
from app.lab.engines.manager.tests.test_manager import SHA, Rig
from app.lab.engines.manager.wiring import LOCAL_DIR_NAME
from conftest import Login, LoginFactory

URL = "/api/lab/engine-manager/local/upload"
INSTALLED = "/api/lab/engine-manager/installed"


@pytest.fixture
def rig(app: Flask, tmp_path: Path) -> Rig:
    rig = Rig(tmp_path, [github_entry(SHA)])
    app.extensions["lab_data_dir"] = tmp_path
    app.extensions["lab_engine_manager"] = rig.manager
    return rig


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


def _form(**changes: object) -> dict[str, object]:
    base: dict[str, object] = {
        "name": "My Server",
        "supportedFormats": ["gguf"],
        "presetType": "llama_cpp",
        "executable": "server",
        "files": [(io.BytesIO(b"binary"), "server"), (io.BytesIO(b"lib"), "libx.so")],
    }
    return base | changes


def _post(client: FlaskClient, owner: Login, **changes: object):  # type: ignore[no-untyped-def]  # werkzeug response
    return client.post(
        URL,
        data=_form(**changes),
        headers=owner.headers,
        content_type="multipart/form-data",
    )


def test_upload_saves_the_files_registers_the_engine_and_returns_201(
    client: FlaskClient, owner: Login, rig: Rig, tmp_path: Path
) -> None:
    response = _post(client, owner)

    assert response.status_code == 201
    assert response.get_json()["id"] == "local-my-server"
    folder = tmp_path / LOCAL_DIR_NAME / "my-server"
    assert (folder / "server").read_bytes() == b"binary"
    assert (folder / "libx.so").read_bytes() == b"lib"
    ids = [e["id"] for e in client.get(INSTALLED).get_json()["items"]]
    assert ids == ["local-my-server"]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no execute bit")
def test_upload_makes_the_uploaded_entry_file_executable(
    client: FlaskClient, owner: Login, rig: Rig, tmp_path: Path
) -> None:
    _post(client, owner)

    entry = tmp_path / LOCAL_DIR_NAME / "my-server" / "server"
    assert entry.stat().st_mode & 0o111


def test_upload_given_no_session_returns_401(client: FlaskClient, rig: Rig) -> None:
    response = client.post(URL, data=_form(), content_type="multipart/form-data")

    assert response.status_code == 401


def test_upload_given_no_csrf_token_returns_403(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    response = client.post(URL, data=_form(), content_type="multipart/form-data")

    assert response.status_code == 403


def test_upload_given_no_files_returns_422(
    client: FlaskClient, owner: Login, rig: Rig
) -> None:
    response = _post(client, owner, files=[])

    assert response.status_code == 422


def test_upload_given_an_executable_that_was_not_uploaded_returns_422(
    client: FlaskClient, owner: Login, rig: Rig, tmp_path: Path
) -> None:
    response = _post(client, owner, executable="other")

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_upload"
    assert not (tmp_path / LOCAL_DIR_NAME / "my-server").exists()


def test_upload_given_a_path_in_a_file_name_keeps_it_inside_the_engine_folder(
    client: FlaskClient, owner: Login, rig: Rig, tmp_path: Path
) -> None:
    files = [(io.BytesIO(b"x"), "../../evil")]

    response = _post(client, owner, files=files, executable="evil")

    assert response.status_code == 201
    assert not (tmp_path / "evil").exists()
    assert (tmp_path / LOCAL_DIR_NAME / "my-server" / "evil").is_file()


def test_upload_given_a_name_already_used_returns_409_and_keeps_the_old_files(
    client: FlaskClient, owner: Login, rig: Rig, tmp_path: Path
) -> None:
    _post(client, owner)

    response = _post(
        client, owner, files=[(io.BytesIO(b"new"), "server")], executable="server"
    )

    assert response.status_code == 409
    old = tmp_path / LOCAL_DIR_NAME / "my-server" / "server"
    assert old.read_bytes() == b"binary"


def test_upload_given_a_rejected_registration_removes_the_saved_files(
    client: FlaskClient, owner: Login, rig: Rig, tmp_path: Path
) -> None:
    response = _post(client, owner, presetType="custom")  # custom needs its arguments

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_local_engine"
    assert not (tmp_path / LOCAL_DIR_NAME / "my-server").exists()


def test_upload_given_an_unknown_preset_returns_422_and_saves_nothing(
    client: FlaskClient, owner: Login, rig: Rig, tmp_path: Path
) -> None:
    response = _post(client, owner, presetType="soap")

    assert response.status_code == 422
    assert list((tmp_path / LOCAL_DIR_NAME).iterdir()) == []


def test_upload_given_a_body_over_the_limit_returns_413(
    client: FlaskClient,
    owner: Login,
    rig: Rig,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(uploads, "MAX_UPLOAD_BYTES", 10)

    response = _post(client, owner)

    assert response.status_code == 413
    assert not (tmp_path / LOCAL_DIR_NAME / "my-server").exists()
