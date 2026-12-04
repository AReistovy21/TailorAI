"""P6.1: training gate, decision D4 (API tests need the core and lab test databases)."""

import uuid
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.lab.hardware.domain import Gpu, Hardware
from app.lab.hardware.store import ProfileStore
from app.lab.quantization.tests.test_quantization_api import (  # noqa: F401  # fixtures
    app,
    data_dir,
    lab_url,
)
from app.lab.training.gate import REQUIREMENTS, evaluate
from conftest import LoginFactory

GIB = 1024**3
URL = "/api/lab/training/gate"


def _hw(free_mb: int | None, os_: str = "Windows", ram_gb: int = 64) -> Hardware:
    gpus = [] if free_mb is None else [Gpu("RTX", free_mb + 1, free_mb)]
    return Hardware(os_, "11", 8, ram_gb * GIB, 10**11, gpus)


def test_requirements_table_has_one_row_per_method() -> None:
    assert set(REQUIREMENTS) == {"qlora", "lora16"}


@pytest.mark.parametrize(
    ("method", "free_mb", "allowed"),
    [
        ("qlora", 6 * 1024, True),
        ("qlora", 6 * 1024 - 1, False),
        ("lora16", 12 * 1024, True),
        ("lora16", 12 * 1024 - 1, False),
    ],
)
def test_evaluate_given_nvidia_free_vram_applies_the_threshold(
    method: str, free_mb: int, allowed: bool
) -> None:
    gate = evaluate(_hw(free_mb), method)
    assert gate.allowed is allowed
    assert (gate.reason is None) is allowed
    assert gate.free_vram_gb == pytest.approx(free_mb / 1024)


def test_evaluate_given_no_gpu_is_not_allowed_with_null_free_vram() -> None:
    gate = evaluate(_hw(None), "qlora")
    assert not gate.allowed and gate.free_vram_gb is None and gate.reason


def test_evaluate_given_several_gpus_uses_the_one_with_most_free_vram() -> None:
    hw = Hardware("Linux", "6", 8, GIB, 1, [Gpu("a", 8000, 2000), Gpu("b", 8000, 7000)])
    assert evaluate(hw, "qlora").allowed


@pytest.mark.parametrize(("ram_gb", "allowed"), [(16, True), (8, False)])
def test_evaluate_given_apple_silicon_uses_unified_memory(
    ram_gb: int, allowed: bool
) -> None:
    gate = evaluate(_hw(None, "Darwin", ram_gb), "qlora")
    assert gate.allowed is allowed and gate.free_vram_gb == ram_gb


def _login(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    tmp_path: Path,
) -> None:
    class Probe:
        def read(self) -> Hardware:
            return _hw(8 * 1024)

    app.extensions["lab_hardware_probe"] = Probe()
    app.extensions["lab_profile_store"] = ProfileStore(tmp_path)
    app.extensions["lab_gpu_bandwidth"] = {}
    login()


def test_gate_endpoint_returns_the_decision(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    tmp_path: Path,
) -> None:
    _login(app, client, login, tmp_path)
    ok = client.get(f"{URL}?method=qlora").get_json()
    assert ok == {
        "method": "qlora",
        "allowed": True,
        "requiredVramGb": 6,
        "freeVramGb": 8,
        "reason": None,
    }
    assert client.get(f"{URL}?method=lora16").get_json()["allowed"] is False


def test_gate_given_an_unknown_machine_returns_404(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    tmp_path: Path,
) -> None:
    _login(app, client, login, tmp_path)
    response = client.get(f"{URL}?method=qlora&machineId={uuid.uuid4()}")
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "machine_not_found"


def test_gate_given_a_bad_method_returns_422(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    tmp_path: Path,
) -> None:
    _login(app, client, login, tmp_path)
    assert client.get(f"{URL}?method=full").status_code == 422
    assert client.get(URL).status_code == 422


def test_gate_without_a_session_returns_401(client: FlaskClient) -> None:
    assert client.get(f"{URL}?method=qlora").status_code == 401
