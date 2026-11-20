"""P1.11: registering a custom engine from a folder, over HTTP and across restarts."""

import json
import threading
from datetime import UTC, datetime
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.lab.engines.builtin import build_registry
from app.lab.engines.custom.service import load_custom_engines
from app.core.errors import ConflictError
from app.lab.engines.custom.service import register_custom_engine
from app.lab.engines.custom.store import CustomEngineRecord, CustomEngineStore
from app.lab.engines.snapshots import SnapshotStore
from conftest import Login, LoginFactory

URL = "/api/lab/engines/custom"
CAPS = {
    "weightFormats": ["Q4_K_M"],
    "kvCacheTypes": ["f16"],
    "maxTokenProbabilities": 128,
    "supportsToolCalls": False,
}


def _engine_folder(root: Path, **changes: object) -> Path:
    folder = root / "engine"
    (folder / "bin").mkdir(parents=True)
    (folder / "bin" / "run.sh").write_bytes(b"#!/bin/sh\n")
    manifest = {
        "name": "my-engine",
        "version": "1.0.0",
        "entry": "bin/run.sh",
        "capabilities": CAPS,
    } | changes
    (folder / "engine_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return folder


@pytest.fixture
def data_dir(app: Flask, tmp_path: Path) -> Path:
    app.extensions["lab_data_dir"] = tmp_path / "data"
    app.extensions["lab_engines"] = build_registry()
    return tmp_path


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


def _post(
    client: FlaskClient, owner: Login, folder: Path | str
) -> tuple[int, dict[str, object]]:
    response = client.post(URL, json={"directory": str(folder)}, headers=owner.headers)
    return response.status_code, response.get_json()


def test_register_given_a_valid_folder_returns_201_and_lists_the_engine_not_installed(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, _engine_folder(data_dir))

    assert status == 201
    assert body == {
        "name": "my-engine",
        "version": "1.0.0",
        "installed": False,
        "memoryOverheadBytes": 1024**3,
        "weightFormats": ["Q4_K_M"],
        "kvCacheTypes": ["f16"],
        "minGpuArch": {},
        "maxTokenProbabilities": 128,
        "supportsToolCalls": False,
    }
    listed = client.get("/api/lab/engines").get_json()["items"]
    assert "my-engine" in [e["name"] for e in listed]


def test_register_stores_a_snapshot_and_the_entry_hash(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    _post(client, owner, _engine_folder(data_dir))

    snapshot = SnapshotStore(data_dir / "data").latest("my-engine", "1.0.0")
    assert snapshot is not None
    assert snapshot.capabilities.max_token_probabilities == 128
    records = CustomEngineStore(data_dir / "data").all()
    assert [r.name for r in records] == ["my-engine"]
    assert len(records[0].entry_sha256) == 64


def test_load_custom_engines_given_a_restart_registers_the_stored_engines(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    _post(client, owner, _engine_folder(data_dir))
    fresh = build_registry()

    load_custom_engines(fresh, CustomEngineStore(data_dir / "data"))

    assert "my-engine" in [spec.name for spec in fresh.specs()]
    assert fresh.is_installed("my-engine") is False


def test_register_given_a_built_in_name_returns_409_and_registers_nothing(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, _engine_folder(data_dir, name="llama.cpp"))

    assert status == 409
    assert body["detail"]["code"] == "engine_name_taken"  # type: ignore[index]
    assert CustomEngineStore(data_dir / "data").all() == []


def test_register_given_the_same_engine_twice_returns_409(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    folder = _engine_folder(data_dir)
    _post(client, owner, folder)

    status, body = _post(client, owner, folder)

    assert status == 409
    assert body["detail"]["code"] == "engine_name_taken"  # type: ignore[index]


def test_register_given_a_folder_without_a_manifest_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, data_dir)

    assert status == 404
    assert body["detail"]["code"] == "manifest_not_found"  # type: ignore[index]


def test_register_given_an_invalid_manifest_returns_422_without_the_value(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    folder = _engine_folder(
        data_dir, capabilities={**CAPS, "supportsToolCalls": "SECRET"}
    )

    status, body = _post(client, owner, folder)

    assert status == 422
    assert body["detail"]["code"] == "invalid_manifest"  # type: ignore[index]
    assert "SECRET" not in json.dumps(body)


def test_register_given_an_entry_outside_the_folder_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, _engine_folder(data_dir, entry="../x"))

    assert status == 422
    assert body["detail"]["code"] == "unsafe_entry"  # type: ignore[index]


def test_register_given_a_relative_directory_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, _ = _post(client, owner, "engine")

    assert status == 422


def test_register_given_no_session_returns_401(client: FlaskClient) -> None:
    assert client.post(URL, json={"directory": "/x"}).status_code == 401


def test_register_given_no_csrf_token_returns_403(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    assert client.post(URL, json={"directory": "/x"}).status_code == 403


def test_snapshot_date_is_utc(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    _post(client, owner, _engine_folder(data_dir))

    snapshot = SnapshotStore(data_dir / "data").latest("my-engine", "1.0.0")

    assert snapshot is not None
    assert snapshot.detected_at.tzinfo is not None
    assert abs((datetime.now(UTC) - snapshot.detected_at).total_seconds()) < 60


def test_load_custom_engines_given_a_stored_built_in_name_skips_it(
    data_dir: Path,
) -> None:
    store = CustomEngineStore(data_dir / "data")
    store.add(CustomEngineRecord("llama.cpp", "99", "/x", "bin/run.sh", "0" * 64, CAPS))
    registry = build_registry()

    load_custom_engines(registry, store)

    versions = [s.version for s in registry.specs() if s.name == "llama.cpp"]
    assert "99" not in versions


def test_load_custom_engines_given_a_corrupt_file_starts_without_them(
    data_dir: Path,
) -> None:
    (data_dir / "data").mkdir()
    (data_dir / "data" / "custom_engines.json").write_text("{nope", encoding="utf-8")
    registry = build_registry()
    before = len(registry.specs())

    load_custom_engines(registry, CustomEngineStore(data_dir / "data"))

    assert len(registry.specs()) == before


def test_register_given_two_simultaneous_requests_for_one_name_only_one_wins(
    data_dir: Path,
) -> None:
    folder = _engine_folder(data_dir)
    registry = build_registry()
    store = CustomEngineStore(data_dir / "data")
    snapshots = SnapshotStore(data_dir / "data")
    outcomes: list[str] = []

    def attempt() -> None:
        try:
            register_custom_engine(registry, store, snapshots, folder)
            outcomes.append("ok")
        except ConflictError:
            outcomes.append("conflict")

    threads = [threading.Thread(target=attempt) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(outcomes) == ["conflict"] * 5 + ["ok"]
    assert len(store.all()) == 1
