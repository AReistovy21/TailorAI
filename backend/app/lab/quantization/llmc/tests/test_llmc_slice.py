"""P2.7e: AutoRound through the API with a fake `compress` (test DBs)."""

import os
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.core.settings import Settings
from app.db.lab import build_lab_sessionmaker
from app.lab.quantization.datasets import resolve_dataset_file
from app.lab.quantization.llmc.plugin import build_llmc_plugins
from app.lab.quantization.llmc.tests.test_llmc_plugin import FakeCompress
from app.lab.quantization.registry import PluginRegistry
from app.lab.quantization.wiring import resolve_source
from app.main import create_app
from conftest import (
    ALLOWED_ORIGIN,
    BACKEND_DIR,
    FakeMailer,
    FakeSessionStore,
    LoginFactory,
    run,
)

OPTIONS = "/api/lab/quantizations/options"
START = "/api/lab/quantizations"
ARTIFACTS = "/api/lab/artifacts"
BODY = {
    "sourceModel": "org/m",
    "method": "autoround-w4a16-awq",
    "format": "awq",
    "engine": "vllm",
    "gpuArch": "8.6",
    "calibrationDataset": "wiki",
}


@pytest.fixture
def lab_url() -> str:
    url = os.environ.get("TEST_LAB_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_LAB_DATABASE_URL to a disposable PostgreSQL database")
    os.environ["LAB_DATABASE_URL"] = url
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini"), ini_section="lab"), "head")

    async def clean() -> None:
        async with build_lab_sessionmaker(url)() as s:
            await s.execute(text("TRUNCATE artifacts"))
            await s.commit()

    run(clean())
    return url


@pytest.fixture
def compress() -> FakeCompress:
    return FakeCompress()


@pytest.fixture
def app(
    core_database_url: str,
    lab_url: str,
    tmp_path: Path,
    compress: FakeCompress,
    session_store: FakeSessionStore,
    mailer: FakeMailer,
) -> Iterator[Flask]:
    source = tmp_path / "models" / "org" / "m"
    source.mkdir(parents=True)
    (source / "config.json").write_text("{}")
    (source / "model.safetensors").write_bytes(b"x" * 4000)
    (tmp_path / "datasets").mkdir()
    (tmp_path / "datasets" / "wiki.txt").write_text("some calibration text")
    plugins = PluginRegistry()
    for plugin in build_llmc_plugins(
        work_dir=tmp_path / "artifacts",
        resolve_source=lambda model_id: resolve_source(tmp_path, model_id),
        resolve_dataset=lambda name: resolve_dataset_file(tmp_path, name),
        compress=compress,
    ):
        plugins.register(plugin)
    settings = Settings(
        core_database_url=core_database_url,
        lab_database_url=lab_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
        lab_data_dir=tmp_path,
        hf_token_key=Fernet.generate_key().decode(),
    )
    yield create_app(
        settings, session_store=session_store, mailer=mailer, quantizers=plugins
    )


def test_options_given_vllm_on_ampere_list_the_three_autoround_methods(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()
    items = client.get(f"{OPTIONS}?engine=vllm&gpuArch=8.6").get_json()["items"]
    by_method = {i["method"]: i for i in items}
    assert by_method["autoround-w4a16-awq"]["label"] == "AutoRound W4A16 (AWQ format)"
    assert by_method["autoround-w4a16-gptq"]["format"] == "gptq"
    assert by_method["autoround-w8a16-gptq"]["label"] == (
        "AutoRound W8A16 (GPTQ format)"
    )
    for method in (
        "autoround-w4a16-awq",
        "autoround-w4a16-gptq",
        "autoround-w8a16-gptq",
    ):
        item = by_method[method]
        assert item["output"] == "folder" and item["calibration"] == "required"
        assert item["enabled"] is True


def test_options_given_no_gpu_block_the_cuda_methods_with_the_reason(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()
    items = client.get(f"{OPTIONS}?engine=vllm").get_json()["items"]
    assert items
    for item in items:
        assert item["enabled"] is False
        assert "NVIDIA GPU" in item["blockedReason"]


def test_start_autoround_returns_202_and_registers_a_folder_artifact(
    client: FlaskClient, login: LoginFactory, compress: FakeCompress
) -> None:
    session = login()
    response = client.post(START, json=BODY, headers=session.headers)
    assert response.status_code == 202
    for _ in range(200):
        listing = client.get(ARTIFACTS).get_json()
        if listing["total"] == 1:
            break
        time.sleep(0.1)
    else:
        raise AssertionError("the job did not register the artifact")
    item = listing["items"][0]
    assert item["isFolder"] is True and item["format"] == "awq"
    assert item["method"] == "autoround-w4a16-awq" and len(item["sha256"]) == 64
    assert [r.variant.bits for r in compress.requests] == [4]


def test_start_autoround_without_a_session_returns_401(client: FlaskClient) -> None:
    assert client.post(START, json=BODY).status_code == 401


def test_start_autoround_on_an_engine_without_awq_returns_422_and_never_runs(
    client: FlaskClient, login: LoginFactory, compress: FakeCompress
) -> None:
    session = login()
    body = {**BODY, "engine": "llama.cpp"}
    response = client.post(START, json=body, headers=session.headers)
    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "recipe_invalid"
    assert compress.requests == []
