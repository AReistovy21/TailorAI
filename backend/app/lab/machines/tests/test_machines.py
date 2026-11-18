import uuid
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.errors import NotFoundError
from app.core.sessions import SESSION_COOKIE, create_session
from app.lab.hardware.domain import Gpu, Hardware
from app.lab.hardware.store import ProfileStore
from app.lab.machines.target import (
    LOCAL_MACHINE_ID,
    MachineTarget,
    resolve_machine_target,
)
from conftest import FakeSessionStore

HARDWARE = Hardware(
    os="Windows",
    os_version="11",
    cpu_count=8,
    ram_total_bytes=16 * 1024**3,
    disk_free_bytes=100 * 1024**3,
    gpus=[Gpu(name="RTX 3060", vram_total_mb=6144, vram_free_mb=5900)],
)


class FakeProbe:
    def read(self) -> Hardware:
        return HARDWARE


@pytest.fixture
def logged_in(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> FlaskClient:
    app.extensions["lab_hardware_probe"] = FakeProbe()
    app.extensions["lab_profile_store"] = ProfileStore(tmp_path)
    app.extensions["lab_gpu_bandwidth"] = {"RTX 3060": 336.0}
    client.set_cookie(SESSION_COOKIE, create_session(session_store, uuid.uuid4()))
    return client


def test_local_machine_id_is_the_fixed_value_of_the_contract() -> None:
    assert LOCAL_MACHINE_ID == uuid.UUID("00000000-0000-0000-0000-000000000001")


def test_resolve_machine_target_given_none_returns_local() -> None:
    assert resolve_machine_target(None) == MachineTarget(
        id=LOCAL_MACHINE_ID, is_local=True
    )


def test_resolve_machine_target_given_local_id_returns_local() -> None:
    assert resolve_machine_target(LOCAL_MACHINE_ID).is_local is True


def test_resolve_machine_target_given_unknown_id_raises_machine_not_found() -> None:
    with pytest.raises(NotFoundError) as error:
        resolve_machine_target(uuid.uuid4())
    assert error.value.code == "machine_not_found"


def test_list_machines_given_session_returns_one_local_entry(
    logged_in: FlaskClient,
) -> None:
    response = logged_in.get("/api/lab/machines")

    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == 1
    [machine] = body["items"]
    assert machine["id"] == str(LOCAL_MACHINE_ID)
    assert machine["isLocal"] is True
    assert machine["status"] == "online"
    assert machine["name"]
    assert machine["hardware"]["cpuCount"] == 8
    assert machine["hardware"]["gpus"][0]["memoryBandwidthGbs"] == 336.0


def test_list_machines_given_no_session_returns_401(client: FlaskClient) -> None:
    response = client.get("/api/lab/machines")

    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


def test_get_hardware_given_local_machine_id_returns_200(
    logged_in: FlaskClient,
) -> None:
    response = logged_in.get(f"/api/lab/hardware?machineId={LOCAL_MACHINE_ID}")

    assert response.status_code == 200
    assert response.get_json()["cpuCount"] == 8


def test_get_hardware_given_unknown_machine_id_returns_404(
    logged_in: FlaskClient,
) -> None:
    response = logged_in.get(f"/api/lab/hardware?machineId={uuid.uuid4()}")

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "machine_not_found"


def test_get_hardware_given_invalid_machine_id_returns_422(
    logged_in: FlaskClient,
) -> None:
    response = logged_in.get("/api/lab/hardware?machineId=not-a-uuid")

    assert response.status_code == 422
