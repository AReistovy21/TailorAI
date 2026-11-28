"""P2.6c: quantization routes (needs the core and lab test database URLs)."""

import os
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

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
from app.lab.quantization.contract import Estimate, PluginMetadata
from app.lab.quantization.registry import PluginRegistry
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

OPTIONS = "/api/lab/quantizations/options"
START = "/api/lab/quantizations"
ARTIFACTS = "/api/lab/artifacts"
BODY = {"sourceModel": "org/m", "method": "fake", "format": "Q4_K_M"}
GGUF_BYTES = b"GGUF-fake"


class FakeQuantizer:
    metadata = PluginMetadata("fake", frozenset({"Q4_K_M", "FP8"}), "none", "cpu", 1)

    def __init__(self, out_dir: Path) -> None:
        self.out_dir = out_dir

    def can_handle(self, recipe: Recipe) -> bool:
        return recipe.format in self.metadata.formats

    def estimate(self, recipe: Recipe) -> Estimate:
        return Estimate(size_bytes=5, seconds=1)

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        job.log("quantizing")
        self.out_dir.mkdir(parents=True, exist_ok=True)
        out = self.out_dir / f"{job.job_id.hex}.gguf"
        out.write_bytes(GGUF_BYTES + job.job_id.bytes)  # unique content per job
        return out

    def verify(self, artifact: Path) -> bool:
        return True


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
    model = tmp_path / "models" / "org" / "m"
    model.mkdir(parents=True)
    (model / "model.safetensors").write_bytes(bytes(10))
    return tmp_path


@pytest.fixture
def app(
    core_database_url: str,
    lab_url: str,
    data_dir: Path,
    session_store: FakeSessionStore,
    mailer: FakeMailer,
) -> Iterator[Flask]:
    plugins = PluginRegistry()
    plugins.register(FakeQuantizer(data_dir / "artifacts"))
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


def wait_for_artifacts(client: FlaskClient, count: int) -> dict[str, Any]:
    for _ in range(100):
        body = client.get(ARTIFACTS).get_json()
        if body["total"] == count:
            return dict(body)
        time.sleep(0.1)
    raise AssertionError("the job did not register the artifact")


def test_options_given_llama_cpp_enables_a_supported_format_and_blocks_the_rest(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()
    items = client.get(f"{OPTIONS}?engine=llama.cpp").get_json()["items"]
    by_format = {i["format"]: i for i in items}
    assert by_format["Q4_K_M"]["enabled"] is True
    assert by_format["Q4_K_M"]["method"] == "fake"
    assert by_format["Q4_K_M"]["calibration"] == "none"
    assert by_format["Q4_K_M"]["label"] == "fake"
    assert by_format["Q4_K_M"]["output"] == "file"
    assert by_format["FP8"]["enabled"] is False
    assert "FP8" in by_format["FP8"]["blockedReason"]


def test_options_given_an_unknown_engine_returns_404(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()
    response = client.get(f"{OPTIONS}?engine=nope")
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "engine_not_found"


def test_start_given_a_downloaded_model_returns_202_and_registers_the_artifact(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    response = client.post(
        START, json={**BODY, "engine": "llama.cpp"}, headers=session.headers
    )
    assert response.status_code == 202
    assert response.get_json()["id"]
    item = wait_for_artifacts(client, 1)["items"][0]
    assert item["sourceModel"] == "org/m" and item["format"] == "Q4_K_M"
    assert item["sizeBytes"] == len(GGUF_BYTES) + 16 and len(item["sha256"]) == 64
    assert item["isFolder"] is False
    assert "path" not in item  # never an absolute host path


def test_start_given_a_model_that_is_not_downloaded_returns_404(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    body = {**BODY, "sourceModel": "org/other", "engine": "llama.cpp"}
    response = client.post(START, json=body, headers=session.headers)
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "source_not_downloaded"


def test_start_given_an_unknown_method_returns_404(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    body = {**BODY, "method": "awq", "engine": "llama.cpp"}
    response = client.post(START, json=body, headers=session.headers)
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "quantizer_not_found"


def test_start_given_a_recipe_the_engine_cannot_use_returns_422_with_the_reason(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    body = {**BODY, "format": "FP8", "engine": "llama.cpp"}
    response = client.post(START, json=body, headers=session.headers)
    assert response.status_code == 422
    detail = response.get_json()["detail"]
    assert detail["code"] == "recipe_invalid" and "FP8" in detail["message"]


def test_start_given_a_traversal_in_the_model_id_is_rejected(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    body = {**BODY, "sourceModel": "../../etc", "engine": "llama.cpp"}
    response = client.post(START, json=body, headers=session.headers)
    assert response.status_code in (404, 422)


def test_start_without_a_session_returns_401(client: FlaskClient) -> None:
    assert client.post(START, json=BODY).status_code == 401


def test_artifacts_only_lists_the_own_artifacts(
    client: FlaskClient, login: LoginFactory
) -> None:
    first = login()
    client.post(START, json={**BODY, "engine": "llama.cpp"}, headers=first.headers)
    wait_for_artifacts(client, 1)
    login()  # another user
    assert client.get(ARTIFACTS).get_json() == {"items": [], "total": 0}


def test_artifacts_given_limit_returns_a_page_and_the_total(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    for _ in range(2):
        client.post(
            START, json={**BODY, "engine": "llama.cpp"}, headers=session.headers
        )
    wait_for_artifacts(client, 2)
    page = client.get(f"{ARTIFACTS}?limit=1&offset=0").get_json()
    assert len(page["items"]) == 1 and page["total"] == 2
