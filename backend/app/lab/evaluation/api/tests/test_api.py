"""P3.8: evaluation routes with a fake benchmark runner (needs both test databases)."""

import os
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select, text

from app.core.errors import DomainError
from app.core.jobs.models import Job, JobStatus
from app.core.settings import Settings
from app.db.lab import build_lab_sessionmaker
from app.lab.artifacts.models import Artifact
from app.lab.evaluation.api.service import ProgressJob
from app.lab.evaluation.benchmarks.runner import BenchmarkRun, TaskResult
from app.lab.evaluation.results.records import MeasureRecord
from app.lab.evaluation.results.service import query_for_owner
from app.main import create_app
from conftest import (
    ALLOWED_ORIGIN,
    BACKEND_DIR,
    FakeMailer,
    FakeSessionStore,
    LoginFactory,
    run,
    sessionmaker_of,
)

START = "/api/lab/evaluations"
COMPARE = "/api/lab/evaluations/compare"
HASH = "a" * 64


class FakeRunner:
    def __init__(self) -> None:
        self.calls: list[tuple[Path, str, int | None]] = []
        self.accuracy: dict[str, float] = {}
        self.error: DomainError | None = None

    def run(
        self,
        artifact: Path,
        benchmark: str,
        limit: int | None,
        data_dir: Path,
        job: ProgressJob,
    ) -> BenchmarkRun:
        self.calls.append((artifact, benchmark, limit))
        if self.error:
            raise self.error
        acc = self.accuracy[artifact.name]
        task = TaskResult(benchmark, acc, 0.01, acc - 0.1, 0.02, 100, "1.0")
        return BenchmarkRun("0.4.9", (task,))


@pytest.fixture
def lab_url() -> str:
    url = os.environ.get("TEST_LAB_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_LAB_DATABASE_URL to a disposable PostgreSQL database")
    os.environ["LAB_DATABASE_URL"] = url
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini"), ini_section="lab"), "head")

    async def clean() -> None:
        async with build_lab_sessionmaker(url)() as s:
            await s.execute(text("TRUNCATE artifacts, result_files CASCADE"))
            await s.commit()

    run(clean())
    return url


@pytest.fixture
def runner() -> FakeRunner:
    return FakeRunner()


@pytest.fixture
def app(
    core_database_url: str,
    lab_url: str,
    tmp_path: Path,
    session_store: FakeSessionStore,
    mailer: FakeMailer,
    runner: FakeRunner,
) -> Iterator[Flask]:
    settings = Settings(
        core_database_url=core_database_url,
        lab_database_url=lab_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
        lab_data_dir=tmp_path,
        hf_token_key=Fernet.generate_key().decode(),
    )
    yield create_app(
        settings,
        session_store=session_store,
        mailer=mailer,
        evaluation_runner=runner,
    )


def add_artifact(
    app: Flask,
    owner: uuid.UUID,
    name: str,
    fmt: str = "FP8",
    is_folder: bool = True,
) -> str:
    async def go() -> str:
        async with app.extensions["lab_sessionmaker"]() as s:
            row = Artifact(
                owner_id=owner,
                source_model="org/m",
                method="m",
                format=fmt,
                recipe_hash=HASH,
                path=f"artifacts/{name}",
                size_bytes=1,
                sha256=uuid.uuid4().hex * 2,
                is_folder=is_folder,
            )
            s.add(row)
            await s.commit()
            return str(row.id)

    return run(go())


def wait_for_job(app: Flask, owner: uuid.UUID, status: JobStatus) -> Job:
    async def get() -> Job | None:
        async with sessionmaker_of(app)() as s:
            return (await s.scalars(select(Job).where(Job.owner_id == owner))).first()

    for _ in range(100):
        job = run(get())
        if job is not None and job.status == status:
            return job
        time.sleep(0.1)
    raise AssertionError(f"the job never reached {status}")


def evaluate(client: FlaskClient, headers: dict[str, str], artifact: str) -> Any:
    body = {"artifactId": artifact, "benchmark": "hellaswag", "limit": 5}
    return client.post(START, json=body, headers=headers)


def test_start_returns_202_with_an_evaluation_job_and_runs_the_runner(
    app: Flask, client: FlaskClient, login: LoginFactory, runner: FakeRunner
) -> None:
    session = login()
    runner.accuracy["a"] = 0.5
    artifact = add_artifact(app, session.user_id, "a")
    response = evaluate(client, session.headers, artifact)
    assert response.status_code == 202
    assert response.get_json()["kind"] == "evaluation"
    wait_for_job(app, session.user_id, JobStatus.SUCCEEDED)
    assert runner.calls[0][1:] == ("hellaswag", 5)
    assert runner.calls[0][0].parts[-2:] == ("artifacts", "a")


def test_compare_after_two_evaluations_returns_the_camel_case_deltas(
    app: Flask, client: FlaskClient, login: LoginFactory, runner: FakeRunner
) -> None:
    session = login()
    runner.accuracy.update({"a": 0.5, "b": 0.4})
    left = add_artifact(app, session.user_id, "a", "BF16")
    right = add_artifact(app, session.user_id, "b", "FP8")
    for artifact in (left, right):
        assert evaluate(client, session.headers, artifact).status_code == 202
        time.sleep(0.5)
    for _ in range(100):
        response = client.get(
            f"{COMPARE}?leftArtifactId={left}&rightArtifactId={right}&dataset=hellaswag"
        )
        if response.status_code == 200:
            break
        time.sleep(0.1)
    body = response.get_json()
    by_kpi = {d["kpiId"]: d for d in body["deltas"]}
    assert by_kpi["acc"]["left"] == 0.5 and by_kpi["acc"]["right"] == 0.4
    assert by_kpi["acc"]["difference"] == pytest.approx(-0.1)
    assert set(by_kpi["acc"]) >= {"unit", "relative", "intervalsOverlap", "warnings"}
    assert body["onlyLeft"] == [] and body["onlyRight"] == []


def test_start_given_a_runner_error_fails_the_job(
    app: Flask, client: FlaskClient, login: LoginFactory, runner: FakeRunner
) -> None:
    session = login()
    runner.error = DomainError("benchmark_unknown", "Unknown benchmark: x.")
    artifact = add_artifact(app, session.user_id, "a")
    assert evaluate(client, session.headers, artifact).status_code == 202
    job = wait_for_job(app, session.user_id, JobStatus.FAILED)
    assert job.error_code == "benchmark_unknown"


def test_start_given_an_unknown_artifact_returns_404(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    response = evaluate(client, session.headers, str(uuid.uuid4()))
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "artifact_not_found"


def test_start_given_an_artifact_of_another_user_returns_404(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    artifact = add_artifact(app, uuid.uuid4(), "a")
    session = login()
    assert evaluate(client, session.headers, artifact).status_code == 404


def test_start_given_a_bad_body_returns_422(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    body = {"artifactId": "nope", "benchmark": "hellaswag", "limit": 0}
    assert client.post(START, json=body, headers=session.headers).status_code == 422


def test_start_without_a_session_returns_401(client: FlaskClient) -> None:
    assert client.post(START, json={}).status_code == 401


def test_compare_given_artifacts_without_records_returns_409(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    left = add_artifact(app, session.user_id, "a", "BF16")
    right = add_artifact(app, session.user_id, "b", "FP8")
    response = client.get(
        f"{COMPARE}?leftArtifactId={left}&rightArtifactId={right}&dataset=hellaswag"
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "no_records"


def test_compare_given_an_artifact_of_another_user_returns_404(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    mine = add_artifact(app, session.user_id, "a")
    theirs = add_artifact(app, uuid.uuid4(), "b")
    response = client.get(
        f"{COMPARE}?leftArtifactId={mine}&rightArtifactId={theirs}&dataset=hellaswag"
    )
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "artifact_not_found"


def test_compare_without_a_session_returns_401(client: FlaskClient) -> None:
    url = f"{COMPARE}?leftArtifactId=x&rightArtifactId=y&dataset=d"
    assert client.get(url).status_code == 401


def test_start_given_a_non_folder_artifact_returns_409_and_queues_nothing(
    app: Flask, client: FlaskClient, login: LoginFactory, runner: FakeRunner
) -> None:
    session = login()
    artifact = add_artifact(app, session.user_id, "a.gguf", "GGUF", is_folder=False)
    response = evaluate(client, session.headers, artifact)
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "evaluation_unsupported"
    assert runner.calls == []


def test_start_given_no_csrf_token_returns_403(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    artifact = add_artifact(app, session.user_id, "a")
    body = {"artifactId": artifact, "benchmark": "hellaswag", "limit": 5}
    assert client.post(START, json=body).status_code == 403


def test_a_missing_eval_extra_fails_the_job_with_its_own_code(
    app: Flask, client: FlaskClient, login: LoginFactory, runner: FakeRunner
) -> None:
    session = login()
    runner.error = DomainError("eval_extra_missing", "x")
    artifact = add_artifact(app, session.user_id, "a")
    assert evaluate(client, session.headers, artifact).status_code == 202
    job = wait_for_job(app, session.user_id, JobStatus.FAILED)
    assert job.error_code == "eval_extra_missing"


def stored(app: Flask, owner: uuid.UUID) -> list[MeasureRecord]:
    async def go() -> list[MeasureRecord]:
        async with app.extensions["lab_sessionmaker"]() as s:
            return await query_for_owner(s, owner, app.extensions["lab_data_dir"])

    return run(go())


def test_the_stored_records_carry_the_identity_of_the_run(
    app: Flask, client: FlaskClient, login: LoginFactory, runner: FakeRunner
) -> None:
    session = login()
    runner.accuracy["a"] = 0.999
    artifact = add_artifact(app, session.user_id, "a")
    assert evaluate(client, session.headers, artifact).status_code == 202
    wait_for_job(app, session.user_id, JobStatus.SUCCEEDED)
    records = {r.kpi_id: r for r in stored(app, session.user_id)}
    acc = records["acc"]
    assert acc.n == 100
    assert acc.ci_low == pytest.approx(0.999 - 1.96 * 0.01)
    assert acc.ci_high == 1.0  # clamped, 0.999 + 0.0196 would exceed it
    assert acc.artifact_sha256 == artifact_hash(app, artifact)
    assert acc.dataset_revision == "unpinned"
    for name in ("config_hash", "env_hash", "catalog_hash"):
        assert len(getattr(acc, name)) == 64


def artifact_hash(app: Flask, artifact: str) -> str:
    async def go() -> str:
        async with app.extensions["lab_sessionmaker"]() as s:
            row = await s.get(Artifact, uuid.UUID(artifact))
            assert row is not None
            return str(row.sha256)

    return run(go())


def test_two_artifacts_of_the_same_format_do_not_mix(
    app: Flask, client: FlaskClient, login: LoginFactory, runner: FakeRunner
) -> None:
    session = login()
    runner.accuracy.update({"a": 0.5, "b": 0.4, "c": 0.3})
    left = add_artifact(app, session.user_id, "a", "FP8")
    twin = add_artifact(app, session.user_id, "b", "FP8")
    right = add_artifact(app, session.user_id, "c", "BF16")
    for artifact in (left, twin, right):
        assert evaluate(client, session.headers, artifact).status_code == 202
        time.sleep(0.5)
    for _ in range(100):
        if len(stored(app, session.user_id)) >= 6:
            break
        time.sleep(0.1)
    response = client.get(
        f"{COMPARE}?leftArtifactId={twin}&rightArtifactId={right}&dataset=hellaswag"
    )
    by_kpi = {d["kpiId"]: d for d in response.get_json()["deltas"]}
    assert by_kpi["acc"]["left"] == 0.4  # the twin, not the other FP8 artifact
    assert "dataset_unpinned" in by_kpi["acc"]["warnings"]
