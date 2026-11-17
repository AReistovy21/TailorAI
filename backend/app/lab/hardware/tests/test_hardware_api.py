import uuid
from pathlib import Path

from flask import Flask
from flask.testing import FlaskClient

from app.fit.auth.csrf import FIT_SESSION_COOKIE, create_fit_session
from app.lab.hardware.schemas import GpuRead, HardwareRead
from app.lab.hardware.store import ProfileStore
from conftest import FakeSessionStore

HARDWARE = HardwareRead(
    os="Windows",
    os_version="11",
    cpu_count=8,
    ram_total_bytes=16 * 1024**3,
    disk_free_bytes=100 * 1024**3,
    gpus=[GpuRead(name="RTX 3060", vram_total_mb=6144, vram_free_mb=5900)],
)


class FakeProbe:
    def read(self) -> HardwareRead:
        return HARDWARE


def test_get_hardware_given_fit_session_returns_200_and_camel_case_body(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore, tmp_path: Path
) -> None:
    app.extensions["lab_hardware_probe"] = FakeProbe()
    app.extensions["lab_profile_store"] = ProfileStore(tmp_path)
    app.extensions["lab_gpu_bandwidth"] = {"RTX 3060": 336.0}
    session_id = create_fit_session(session_store, uuid.uuid4())
    client.set_cookie(FIT_SESSION_COOKIE, session_id)

    response = client.get("/api/lab/hardware")

    assert response.status_code == 200
    assert response.get_json() == {
        "os": "Windows",
        "osVersion": "11",
        "cpuCount": 8,
        "ramTotalBytes": 16 * 1024**3,
        "diskFreeBytes": 100 * 1024**3,
        "gpus": [
            {
                "name": "RTX 3060",
                "vramTotalMb": 6144,
                "vramFreeMb": 5900,
                "memoryBandwidthGbs": 336.0,
                "bandwidthSource": "lookup",
            }
        ],
    }


def test_get_hardware_given_no_session_returns_401(
    app: Flask, client: FlaskClient
) -> None:
    app.extensions["lab_hardware_probe"] = FakeProbe()

    response = client.get("/api/lab/hardware")

    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"
