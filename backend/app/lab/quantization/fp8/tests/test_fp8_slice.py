"""P2.7c: the FP8 plugin through run_quantization and the API (needs the test DBs)."""

import os
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.core.jobs.runner import JobContext
from app.core.settings import Settings
from app.db.lab import build_lab_sessionmaker
from app.lab.artifacts.hashing import hash_artifact
from app.lab.quantization.fp8.plugin import Fp8Quantizer, build_fp8_plugin
from app.lab.quantization.fp8.tests.fp8_fixtures import FakeJob, make_model
from app.lab.quantization.registry import PluginRegistry
from app.lab.quantization.service import run_quantization
from app.lab.quantization.wiring import resolve_source
from app.lab.recipes.schema import Recipe
from app.main import create_app
from conftest import (
    ALLOWED_ORIGIN,
    BACKEND_DIR,
    FakeMailer,
    FakeSessionStore,
    LoginFactory,
    run,
)

OWNER = uuid.UUID("00000000-0000-0000-0000-0000000000ab")
RECIPE = Recipe(source_model="org/m", method="fp8", format="fp8")
OPTIONS = "/api/lab/quantizations/options"
START = "/api/lab/quantizations"
ARTIFACTS = "/api/lab/artifacts"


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
def data_dir(tmp_path: Path) -> Path:
    make_model(tmp_path / "models" / "org" / "m")
    return tmp_path


def fp8(data_dir: Path) -> Fp8Quantizer:
    plugin = build_fp8_plugin(
        work_dir=data_dir / "artifacts",
        resolve_source=lambda model_id: resolve_source(data_dir, model_id),
    )
    assert plugin is not None
    return plugin


def test_run_registers_one_folder_artifact(lab_url: str, data_dir: Path) -> None:
    plugins = PluginRegistry()
    plugins.register(fp8(data_dir))

    async def go() -> None:
        async with build_lab_sessionmaker(lab_url)() as s:
            job = cast(JobContext, FakeJob())
            a = await run_quantization(s, plugins, data_dir, OWNER, RECIPE, job)
            out = data_dir / a.path
            digest = hash_artifact(out)
            assert a.is_folder is True and out.is_dir()
            assert a.path.startswith("artifacts/")
            assert a.sha256 == digest.sha256
            files = [f for f in out.rglob("*") if f.is_file()]
            assert a.size_bytes == sum(f.stat().st_size for f in files)
            assert a.method == "fp8" and a.format == "fp8"

    run(go())


@pytest.fixture
def app(
    core_database_url: str,
    lab_url: str,
    data_dir: Path,
    session_store: FakeSessionStore,
    mailer: FakeMailer,
) -> Iterator[Flask]:
    plugins = PluginRegistry()
    plugins.register(fp8(data_dir))
    settings = Settings(
        core_database_url=core_database_url,
        lab_database_url=lab_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
        lab_data_dir=data_dir,
        hf_token_key=Fernet.generate_key().decode(),
    )
    yield create_app(
        settings, session_store=session_store, mailer=mailer, quantizers=plugins
    )


def test_options_given_vllm_on_hopper_enable_fp8(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()
    items = client.get(f"{OPTIONS}?engine=vllm&gpuArch=9.0").get_json()["items"]
    (item,) = [i for i in items if i["format"] == "fp8"]
    assert item["method"] == "fp8" and item["label"] == "FP8"
    assert item["output"] == "folder" and item["enabled"] is True
    assert item["calibration"] == "none"


def test_options_given_llama_cpp_block_fp8_with_the_reason(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()
    items = client.get(f"{OPTIONS}?engine=llama.cpp").get_json()["items"]
    (item,) = [i for i in items if i["format"] == "fp8"]
    assert item["enabled"] is False
    assert "fp8" in item["blockedReason"]


def test_start_fp8_returns_202_and_registers_a_folder_artifact(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    body = {
        "sourceModel": "org/m",
        "method": "fp8",
        "format": "fp8",
        "engine": "vllm",
        "gpuArch": "9.0",
    }
    response = client.post(START, json=body, headers=session.headers)
    assert response.status_code == 202
    for _ in range(200):
        listing = client.get(ARTIFACTS).get_json()
        if listing["total"] == 1:
            break
        time.sleep(0.1)
    else:
        raise AssertionError("the job did not register the artifact")
    item = listing["items"][0]
    assert item["isFolder"] is True and item["format"] == "fp8"
    assert len(item["sha256"]) == 64 and item["sizeBytes"] > 0
