"""P2.9b: quantization history (needs the core and lab test database URLs)."""

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.core.jobs.runner import JobContext
from app.core.settings import Settings
from app.db.lab import build_lab_sessionmaker
from app.lab.quantization.contract import Estimate, PluginMetadata
from app.lab.quantization.registry import PluginRegistry
from app.lab.quantization.tests.test_quantization_api import (  # noqa: F401  # fixtures
    BODY,
    START,
    FakeQuantizer,
    data_dir,
    lab_url,
)
from app.lab.recipes.schema import Recipe
from app.main import create_app
from conftest import (
    ALLOWED_ORIGIN,
    FakeMailer,
    FakeSessionStore,
    LoginFactory,
    run,
)

HISTORY = "/api/lab/quantizations"
FINAL = {"succeeded", "failed", "cancelled"}


class BoomQuantizer:
    """A quantizer whose job always fails."""

    metadata = PluginMetadata("boom", frozenset({"Q4_K_M"}), "none", "cpu", 1)

    def can_handle(self, recipe: Recipe) -> bool:
        return recipe.format in self.metadata.formats

    def estimate(self, recipe: Recipe) -> Estimate:
        return Estimate(size_bytes=5, seconds=1)

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        job.log("about to fail")
        raise RuntimeError("secret internal detail")

    def verify(self, artifact: Path) -> bool:
        return True


@pytest.fixture(autouse=True)
def clean_runs(lab_url: str) -> None:  # noqa: F811  # fixture of the imported module
    async def clean() -> None:
        async with build_lab_sessionmaker(lab_url)() as s:
            await s.execute(text("TRUNCATE quantization_runs"))
            await s.commit()

    run(clean())


@pytest.fixture
def app(  # noqa: F811  # same app as the quantization API tests, plus a failing plugin
    core_database_url: str,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
    session_store: FakeSessionStore,
    mailer: FakeMailer,
) -> Iterator[Flask]:
    plugins = PluginRegistry()
    plugins.register(FakeQuantizer(data_dir / "artifacts"))
    plugins.register(BoomQuantizer())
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


def start(client: FlaskClient, headers: dict[str, str], **extra: object) -> None:
    response = client.post(
        START, json={**BODY, "engine": "llama.cpp", **extra}, headers=headers
    )
    assert response.status_code == 202


def wait_for_runs(client: FlaskClient, count: int) -> dict[str, Any]:
    """The history once it has `count` runs and all of them are final."""
    for _ in range(100):
        body = dict(client.get(HISTORY).get_json())
        if body["total"] == count and all(i["status"] in FINAL for i in body["items"]):
            return body
        time.sleep(0.1)
    raise AssertionError("the runs did not reach a final status")


def test_history_given_a_finished_run_lists_its_recipe_status_and_artifact(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    start(client, session.headers)
    item = wait_for_runs(client, 1)["items"][0]
    assert item["sourceModel"] == "org/m" and item["method"] == "fake"
    assert item["format"] == "Q4_K_M" and item["engine"] == "llama.cpp"
    assert item["calibrationDataset"] is None
    assert item["status"] == "succeeded" and item["errorCode"] is None
    assert isinstance(item["durationSeconds"], int) and item["durationSeconds"] >= 0
    assert item["artifactId"]
    assert item["jobId"] and item["recipeHash"] and item["machineId"]


def test_history_given_a_failed_run_lists_it_with_a_generic_error_and_no_artifact(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    start(client, session.headers, method="boom")
    item = wait_for_runs(client, 1)["items"][0]
    assert item["status"] == "failed" and item["errorCode"] == "quantization_failed"
    assert item["artifactId"] is None
    assert "secret internal detail" not in str(item)


def test_history_given_several_runs_returns_newest_first_with_a_page_and_the_total(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    start(client, session.headers)
    start(client, session.headers, method="boom")
    everything = wait_for_runs(client, 2)["items"]
    assert [i["method"] for i in everything] == ["boom", "fake"]
    page = client.get(f"{HISTORY}?limit=1&offset=1").get_json()
    assert page["total"] == 2 and [i["method"] for i in page["items"]] == ["fake"]


def test_history_only_lists_the_own_runs(
    client: FlaskClient, login: LoginFactory
) -> None:
    first = login()
    start(client, first.headers)
    wait_for_runs(client, 1)
    login()  # another user
    assert client.get(HISTORY).get_json() == {"items": [], "total": 0}


def test_history_given_a_limit_out_of_range_returns_422(
    client: FlaskClient, login: LoginFactory
) -> None:
    login()
    assert client.get(f"{HISTORY}?limit=0").status_code == 422


def test_history_without_a_session_returns_401(client: FlaskClient) -> None:
    assert client.get(HISTORY).status_code == 401
