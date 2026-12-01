"""P2.7e: the options endpoint lists the three AutoRound methods (test DBs)."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient

from app.core.settings import Settings
from app.lab.quantization.llmc.plugin import CompressRequest, build_llmc_plugins
from app.lab.quantization.registry import PluginRegistry
from app.main import create_app
from conftest import ALLOWED_ORIGIN, FakeMailer, FakeSessionStore, LoginFactory

OPTIONS = "/api/lab/quantizations/options"


def never(request: CompressRequest) -> None:
    raise AssertionError("listing options must not quantize")


@pytest.fixture
def app(
    core_database_url: str,
    tmp_path: Path,
    session_store: FakeSessionStore,
    mailer: FakeMailer,
) -> Iterator[Flask]:
    lab_url = os.environ.get("TEST_LAB_DATABASE_URL")
    if not lab_url:
        pytest.fail("Set TEST_LAB_DATABASE_URL to a disposable PostgreSQL database")
    plugins = PluginRegistry()
    for plugin in build_llmc_plugins(
        work_dir=tmp_path / "artifacts",
        resolve_source=lambda model_id: tmp_path / "models" / model_id,
        resolve_dataset=lambda name: tmp_path / f"{name}.txt",
        compress=never,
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
