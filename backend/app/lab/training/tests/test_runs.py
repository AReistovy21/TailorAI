"""P6.3: LoRA / QLoRA training runs API, job lifecycle, and migration tests."""

import io
import json
import threading
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select, text

from app.core.errors import ConflictError
from app.core.jobs.models import Job, JobLog, JobStatus
from app.core.jobs.runner import JobContext, JobRunner
from app.core.settings import Settings
from app.db.core import build_core_sessionmaker
from app.db.lab import build_lab_sessionmaker
from app.lab.artifacts.hashing import hash_artifact as real_hash_artifact
from app.lab.downloads.domain import DownloadRecord
from app.lab.downloads.store import DownloadStore
from app.lab.hardware.domain import Gpu, Hardware
from app.lab.hardware.store import ProfileStore
from app.lab.quantization.tests.test_quantization_api import (  # noqa: F401
    data_dir,
    lab_url,
)
from app.lab.training import runs as runs_service
from app.lab.training.models import TrainingDataset, TrainingRun
from app.lab.training.trainer import TrainContext, TrainOutcome, TrainSpec
from app.main import create_app
from conftest import (
    ALLOWED_ORIGIN,
    BACKEND_DIR,
    FakeMailer,
    FakeSessionStore,
    Login,
    LoginFactory,
    run,
    sign_in,
)

RUNS_URL = "/api/lab/training-runs"
DATASETS_URL = "/api/lab/training-datasets"
ARTIFACTS_URL = "/api/lab/artifacts"
JOBS_URL = "/api/lab/jobs"
GIB = 1024**3


def _hw(free_mb: int | None) -> Hardware:
    gpus = [] if free_mb is None else [Gpu("RTX", free_mb + 1024, free_mb)]
    return Hardware("Linux", "6", 8, 64 * GIB, 10**11, gpus)


class _FakeProbe:
    def __init__(self, free_mb: int | None = 16 * 1024) -> None:
        self.free_mb = free_mb

    def read(self) -> Hardware:
        return _hw(self.free_mb)


class FakeTrainer:
    """In-memory Trainer for API tests; writes fake adapter files and logs steps."""

    def __init__(self) -> None:
        self.missing_dependency: bool = False
        self.fail_with: Exception | None = None
        self.started = threading.Event()
        self.release: threading.Event | None = None
        self.specs: list[TrainSpec] = []
        self.output_dirs: list[Path] = []

    def check_dependencies(self, method: str) -> None:
        if self.missing_dependency:
            raise ConflictError(
                "training_dependency_missing",
                f"Missing required packages for {method}.",
            )

    def train(self, spec: TrainSpec, ctx: TrainContext) -> TrainOutcome:
        self.specs.append(spec)
        self.output_dirs.append(spec.output_dir)
        spec.output_dir.mkdir(parents=True, exist_ok=True)
        (spec.output_dir / "adapter_config.json").write_text(
            json.dumps({"r": spec.rank, "lora_alpha": spec.alpha}),
            encoding="utf-8",
        )
        (spec.output_dir / "adapter_model.safetensors").write_bytes(
            b"fake-adapter-weights-" + str(spec.seed).encode()
        )
        self.started.set()
        if self.release is not None:
            self.release.wait(timeout=10)
        if ctx.is_cancelled():
            return TrainOutcome(steps=0, final_loss=None)
        if self.fail_with is not None:
            raise self.fail_with
        steps = spec.max_steps or 2
        final_loss = 0.0
        for step in range(1, steps + 1):
            if ctx.is_cancelled():
                return TrainOutcome(steps=step - 1, final_loss=None)
            final_loss = round(1.0 / step, 4)
            ctx.log(
                json.dumps(
                    {
                        "step": step,
                        "totalSteps": steps,
                        "loss": final_loss,
                        "learningRate": spec.learning_rate,
                    }
                )
            )
            ctx.set_progress(min(99, step * 100 // steps), f"Step {step}/{steps}")
        return TrainOutcome(steps=steps, final_loss=final_loss)


@pytest.fixture
def fake_trainer() -> FakeTrainer:
    return FakeTrainer()


@pytest.fixture
def fake_probe() -> _FakeProbe:
    return _FakeProbe(free_mb=16 * 1024)


@pytest.fixture
def app(
    core_database_url: str,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
    session_store: FakeSessionStore,
    mailer: FakeMailer,
    fake_trainer: FakeTrainer,
    fake_probe: _FakeProbe,
) -> Iterator[Flask]:
    settings = Settings(
        core_database_url=core_database_url,
        lab_database_url=lab_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
        hf_token_key=Fernet.generate_key().decode(),
        lab_data_dir=data_dir,
    )
    flask_app = create_app(
        settings=settings,
        session_store=session_store,
        mailer=mailer,
        trainer=fake_trainer,
    )
    flask_app.extensions["lab_hardware_probe"] = fake_probe
    flask_app.extensions["lab_profile_store"] = ProfileStore(data_dir)
    flask_app.extensions["lab_gpu_bandwidth"] = {}
    flask_app.config["TESTING"] = True

    async def clean() -> None:
        async with build_lab_sessionmaker(lab_url)() as s:
            await s.execute(
                text("TRUNCATE training_runs, training_datasets, artifacts")
            )
            await s.commit()

    run(clean())
    yield flask_app


def _seed_folder_download(
    root: Path, owner_id: uuid.UUID, model_id: str = "org/m"
) -> None:
    folder = root / "models" / model_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "model.safetensors").write_bytes(b"weights")
    store = DownloadStore(root)
    store.write(
        DownloadRecord(
            job_id=str(uuid.uuid4()),
            owner_id=str(owner_id),
            model_id=model_id,
            file_name="",
            size_bytes=7,
            sha256="a" * 64,
            kind="folder",
        )
    )


def _import_dataset(client: FlaskClient, session: Login) -> str:
    content = (
        json.dumps({"prompt": "hi", "completion": "hello"})
        + "\n"
        + json.dumps({"prompt": "bye", "completion": "goodbye"})
        + "\n"
    ).encode()
    resp = client.post(
        DATASETS_URL,
        data={"file": (io.BytesIO(content), "train.jsonl")},
        headers=session.headers,
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    return str(resp.get_json()["id"])


def _wait_job(
    app: Flask,  # noqa: F811
    core_database_url: str,
    job_id: str,
    timeout: float = 5.0,
) -> dict[str, object]:
    runner = app.extensions["jobs_runner"]
    jid = uuid.UUID(job_id)

    async def read() -> tuple[str, str | None] | None:
        async with build_core_sessionmaker(core_database_url)() as s:
            job = await s.scalar(select(Job).where(Job.id == jid))
            if job is None:
                return None
            return str(job.status), job.error_code

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        row = run(read())
        if (
            row is not None
            and row[0] in ("succeeded", "failed", "cancelled")
            and not runner.is_active(jid)
        ):
            return {"status": row[0], "errorCode": row[1]}
        time.sleep(0.05)
    raise AssertionError(f"Job {job_id} did not finish within {timeout}s")


def _job_logs(core_database_url: str, job_id: str) -> list[str]:
    async def read() -> list[str]:
        async with build_core_sessionmaker(core_database_url)() as s:
            rows = await s.scalars(
                select(JobLog.line)
                .where(JobLog.job_id == uuid.UUID(job_id))
                .order_by(JobLog.seq)
            )
            return list(rows)

    return run(read())


def _base_body(dataset_id: str, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "baseModel": "org/m",
        "datasetId": dataset_id,
        "method": "qlora",
    }
    body.update(overrides)
    return body


def test_start_training_given_valid_request_succeeds_and_registers_adapter_artifact(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)

    resp = client.post(
        RUNS_URL,
        json=_base_body(dataset_id, maxSteps=3, seed=7),
        headers=session.headers,
    )
    assert resp.status_code == 202
    job = resp.get_json()
    assert job["kind"] == "training"

    finished = _wait_job(app, core_database_url, job["id"])
    assert finished["status"] == "succeeded"

    logs = _job_logs(core_database_url, job["id"])
    assert len(logs) == 4
    parsed = [json.loads(line) for line in logs]
    assert parsed[0] == {
        "step": 1,
        "totalSteps": 3,
        "loss": 1.0,
        "learningRate": 0.0002,
    }
    assert parsed[-1] == {"done": {"steps": 3, "finalLoss": 0.3333}}

    listed = client.get(RUNS_URL).get_json()
    assert listed["total"] == 1
    run_item = listed["items"][0]
    assert run_item["jobId"] == job["id"]
    assert run_item["baseModel"] == "org/m"
    assert run_item["datasetId"] == dataset_id
    assert run_item["status"] == "succeeded"
    assert run_item["errorCode"] is None
    assert run_item["finalLoss"] == pytest.approx(0.3333)
    assert isinstance(run_item["durationSeconds"], int)
    assert run_item["durationSeconds"] >= 0
    assert run_item["adapterArtifactId"] is not None
    assert run_item["params"] == {
        "method": "qlora",
        "rank": 16,
        "alpha": 32,
        "learningRate": 0.0002,
        "epochs": 1,
        "batchSize": 4,
        "maxSeqLength": 1024,
        "maxSteps": 3,
        "seed": 7,
    }

    got = client.get(f"{RUNS_URL}/{run_item['id']}")
    assert got.status_code == 200
    assert got.get_json() == run_item

    artifacts = client.get(ARTIFACTS_URL).get_json()
    assert artifacts["total"] == 1
    art = artifacts["items"][0]
    assert art["id"] == run_item["adapterArtifactId"]
    assert art["format"] == "adapter"
    assert art["isFolder"] is True
    assert art["method"] == "qlora"
    assert art["sourceModel"] == "org/m"
    assert art["sizeBytes"] > 0
    assert len(art["sha256"]) == 64


def test_start_training_given_cancel_marks_cancelled_and_cleans_output_dir(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
    fake_trainer: FakeTrainer,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)
    fake_trainer.release = threading.Event()

    resp = client.post(RUNS_URL, json=_base_body(dataset_id), headers=session.headers)
    assert resp.status_code == 202
    job_id = resp.get_json()["id"]
    assert fake_trainer.started.wait(timeout=5)

    cancel_resp = client.post(f"{JOBS_URL}/{job_id}/cancel", headers=session.headers)
    assert cancel_resp.status_code == 202
    fake_trainer.release.set()

    finished = _wait_job(app, core_database_url, job_id)
    assert finished["status"] == "cancelled"

    # Wait briefly for the worker thread to finish updating the Lab DB run row.
    deadline = time.monotonic() + 5.0
    run_item = None
    while time.monotonic() < deadline:
        run_item = client.get(RUNS_URL).get_json()["items"][0]
        if run_item["status"] == "cancelled":
            break
        time.sleep(0.05)
    assert run_item is not None
    assert run_item["status"] == "cancelled"
    assert run_item["adapterArtifactId"] is None
    assert not fake_trainer.output_dirs[0].exists()
    assert client.get(ARTIFACTS_URL).get_json()["total"] == 0


def test_start_training_given_trainer_error_marks_failed_and_leaves_no_artifact(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
    fake_trainer: FakeTrainer,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)
    fake_trainer.fail_with = RuntimeError("crash at C:\\secret\\host\\path")

    resp = client.post(RUNS_URL, json=_base_body(dataset_id), headers=session.headers)
    assert resp.status_code == 202
    job_id = resp.get_json()["id"]
    finished = _wait_job(app, core_database_url, job_id)
    assert finished["status"] == "failed"

    run_item = client.get(RUNS_URL).get_json()["items"][0]
    assert run_item["status"] == "failed"
    assert run_item["errorCode"] == "training_failed"
    assert run_item["adapterArtifactId"] is None
    assert "secret" not in (run_item["message"] or "")
    assert not fake_trainer.output_dirs[0].exists()
    assert client.get(ARTIFACTS_URL).get_json()["total"] == 0


def test_start_training_given_live_training_returns_409_training_running(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
    fake_trainer: FakeTrainer,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)
    fake_trainer.release = threading.Event()

    first = client.post(RUNS_URL, json=_base_body(dataset_id), headers=session.headers)
    assert first.status_code == 202
    assert fake_trainer.started.wait(timeout=5)
    try:
        second = client.post(
            RUNS_URL, json=_base_body(dataset_id), headers=session.headers
        )
        assert second.status_code == 409
        assert second.get_json()["detail"]["code"] == "training_running"
    finally:
        fake_trainer.release.set()
        _wait_job(app, core_database_url, first.get_json()["id"])


def test_start_training_given_missing_resources_returns_404(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
) -> None:
    session = login()
    dataset_id = _import_dataset(client, session)

    # Model not downloaded by this user
    r_model = client.post(
        RUNS_URL, json=_base_body(dataset_id), headers=session.headers
    )
    assert r_model.status_code == 404
    assert r_model.get_json()["detail"]["code"] == "model_file_not_found"

    # Seed model, test missing dataset
    _seed_folder_download(data_dir, session.user_id)
    r_ds = client.post(
        RUNS_URL,
        json=_base_body(str(uuid.uuid4())),
        headers=session.headers,
    )
    assert r_ds.status_code == 404
    assert r_ds.get_json()["detail"]["code"] == "training_dataset_not_found"

    # Unknown machine
    r_machine = client.post(
        RUNS_URL,
        json=_base_body(dataset_id, machineId=str(uuid.uuid4())),
        headers=session.headers,
    )
    assert r_machine.status_code == 404
    assert r_machine.get_json()["detail"]["code"] == "machine_not_found"

    # Unknown run id
    r_run = client.get(f"{RUNS_URL}/{uuid.uuid4()}")
    assert r_run.status_code == 404
    assert r_run.get_json()["detail"]["code"] == "training_run_not_found"


def test_start_training_given_hardware_below_d4_returns_409_hardware_insufficient(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    fake_probe: _FakeProbe,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)
    fake_probe.free_mb = 4 * 1024  # below qlora 6 GB D4 minimum

    resp = client.post(
        RUNS_URL, json=_base_body(dataset_id, method="qlora"), headers=session.headers
    )
    assert resp.status_code == 409
    detail = resp.get_json()["detail"]
    assert detail["code"] == "hardware_insufficient"
    assert "6" in detail["message"]


def test_start_training_given_missing_dependency_returns_409(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    fake_trainer: FakeTrainer,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)
    fake_trainer.missing_dependency = True

    resp = client.post(RUNS_URL, json=_base_body(dataset_id), headers=session.headers)
    assert resp.status_code == 409
    assert resp.get_json()["detail"]["code"] == "training_dependency_missing"
    assert client.get(RUNS_URL).get_json()["total"] == 0


@pytest.mark.parametrize(
    ("overrides", "expected_code"),
    [
        ({"rank": 3}, None),
        ({"rank": 4, "alpha": 33}, "alpha_rank_invalid"),
        ({"method": "full"}, None),
        ({"baseModel": "org/m/file.gguf"}, "invalid_model_kind"),
        ({"baseModel": "../outside"}, "invalid_model_file"),
        ({"unknownField": 1}, None),
    ],
)
def test_start_training_given_invalid_body_returns_422(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    overrides: dict[str, object],
    expected_code: str | None,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)

    resp = client.post(
        RUNS_URL,
        json=_base_body(dataset_id, **overrides),
        headers=session.headers,
    )
    assert resp.status_code == 422
    if expected_code is not None:
        assert resp.get_json()["detail"]["code"] == expected_code


def test_training_runs_without_session_returns_401_and_without_csrf_returns_403(
    client: FlaskClient,
    login: LoginFactory,
) -> None:
    assert client.post(RUNS_URL, json={}).status_code == 401
    assert client.get(RUNS_URL).status_code == 401
    assert client.get(f"{RUNS_URL}/{uuid.uuid4()}").status_code == 401

    login()
    # Logged in, but missing X-CSRF-Token header
    resp = client.post(RUNS_URL, json={})
    assert resp.status_code == 403


def test_list_and_get_training_runs_enforce_pagination_and_owner_isolation(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
) -> None:
    owner_a = login()
    _seed_folder_download(data_dir, owner_a.user_id)
    ds_a = _import_dataset(client, owner_a)

    job1 = client.post(
        RUNS_URL, json=_base_body(ds_a, seed=1), headers=owner_a.headers
    ).get_json()["id"]
    _wait_job(app, core_database_url, job1)
    job2 = client.post(
        RUNS_URL, json=_base_body(ds_a, seed=2), headers=owner_a.headers
    ).get_json()["id"]
    _wait_job(app, core_database_url, job2)

    page = client.get(f"{RUNS_URL}?limit=1&offset=0").get_json()
    assert page["total"] == 2
    assert len(page["items"]) == 1
    run_a_id = page["items"][0]["id"]
    assert page["items"][0]["jobId"] == job2

    owner_b = login()
    assert client.get(RUNS_URL).get_json() == {"items": [], "total": 0}
    other_get = client.get(f"{RUNS_URL}/{run_a_id}")
    assert other_get.status_code == 404
    assert other_get.get_json()["detail"]["code"] == "training_run_not_found"

    # Owner B cannot use Owner A's dataset either
    _seed_folder_download(data_dir, owner_b.user_id)
    other_ds = client.post(RUNS_URL, json=_base_body(ds_a), headers=owner_b.headers)
    assert other_ds.status_code == 404
    assert other_ds.get_json()["detail"]["code"] == "training_dataset_not_found"


def test_lab_migration_0010_has_single_head_and_downgrades_cleanly(
    lab_url: str,  # noqa: F811
) -> None:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"), ini_section="lab")
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["0010"]
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "-1")
    command.upgrade(cfg, "head")


def test_ghost_runs_reconcile_status_from_core_job(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
    lab_url: str,  # noqa: F811
    fake_trainer: FakeTrainer,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)
    machine_id = uuid.uuid4()

    cancelled_job_id = uuid.uuid4()
    cancelled_run_id = uuid.uuid4()
    ghost_job_id = uuid.uuid4()
    ghost_run_id = uuid.uuid4()

    async def seed_ghosts() -> None:
        async with build_core_sessionmaker(core_database_url)() as cs:
            cs.add_all(
                [
                    Job(
                        id=cancelled_job_id,
                        owner_id=session.user_id,
                        kind="training",
                        machine_id=machine_id,
                        status=JobStatus.CANCELLED,
                    ),
                    Job(
                        id=ghost_job_id,
                        owner_id=session.user_id,
                        kind="training",
                        machine_id=machine_id,
                        status=JobStatus.RUNNING,
                        created_at=datetime.now(UTC) - timedelta(seconds=31),
                    ),
                ]
            )
            await cs.commit()
        async with build_lab_sessionmaker(lab_url)() as ls:
            ls.add_all(
                [
                    TrainingRun(
                        id=cancelled_run_id,
                        owner_id=session.user_id,
                        job_id=cancelled_job_id,
                        base_model="org/m",
                        dataset_id=uuid.UUID(dataset_id),
                        machine_id=machine_id,
                        method="qlora",
                        rank=16,
                        alpha=32,
                        learning_rate=0.0002,
                        epochs=1,
                        batch_size=4,
                        max_seq_length=1024,
                        max_steps=2,
                        seed=42,
                        status="queued",
                    ),
                    TrainingRun(
                        id=ghost_run_id,
                        owner_id=session.user_id,
                        job_id=ghost_job_id,
                        base_model="org/m",
                        dataset_id=uuid.UUID(dataset_id),
                        machine_id=machine_id,
                        method="qlora",
                        rank=16,
                        alpha=32,
                        learning_rate=0.0002,
                        epochs=1,
                        batch_size=4,
                        max_seq_length=1024,
                        max_steps=2,
                        seed=42,
                        status="running",
                    ),
                ]
            )
            await ls.commit()

    run(seed_ghosts())

    # Start a live run to verify active runs stay running and done stay untouched.
    fake_trainer.release = threading.Event()
    resp = client.post(RUNS_URL, json=_base_body(dataset_id), headers=session.headers)
    assert resp.status_code == 202
    active_job_id = resp.get_json()["id"]
    assert fake_trainer.started.wait(timeout=5)
    try:
        listed = client.get(RUNS_URL).get_json()["items"]
        by_id = {item["id"]: item for item in listed}

        # 1) Cancelled-before-start run shows "cancelled"
        assert by_id[str(cancelled_run_id)]["status"] == "cancelled"
        got_cancelled = client.get(f"{RUNS_URL}/{cancelled_run_id}").get_json()
        assert got_cancelled["status"] == "cancelled"

        # 2) Running row whose job is not active shows failed / interrupted
        ghost = by_id[str(ghost_run_id)]
        assert ghost["status"] == "failed"
        assert ghost["errorCode"] == "interrupted"
        assert ghost["message"] == "The server restarted during training"
        got_ghost = client.get(f"{RUNS_URL}/{ghost_run_id}").get_json()
        assert got_ghost["status"] == "failed"
        assert got_ghost["errorCode"] == "interrupted"
        assert got_ghost["message"] == "The server restarted during training"

        # 3) Active run still shows "running"
        active_items = [i for i in listed if i["jobId"] == active_job_id]
        assert len(active_items) == 1
        active_run_id = active_items[0]["id"]
        assert active_items[0]["status"] == "running"
        assert (
            client.get(f"{RUNS_URL}/{active_run_id}").get_json()["status"] == "running"
        )
    finally:
        fake_trainer.release.set()
        _wait_job(app, core_database_url, active_job_id)

    # 4) Finished run is untouched
    got_done = client.get(f"{RUNS_URL}/{active_run_id}").get_json()
    assert got_done["status"] == "succeeded"
    assert got_done["errorCode"] is None


def test_start_training_given_8_parallel_requests_allows_only_one(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    session_store: FakeSessionStore,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
    fake_trainer: FakeTrainer,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)
    fake_trainer.release = threading.Event()

    n = 8
    barrier = threading.Barrier(n)
    results: list[tuple[int, dict[str, object]]] = []
    results_lock = threading.Lock()

    def worker() -> None:
        with app.test_client() as local_client:
            local_login = sign_in(local_client, session_store, session.user_id)
            barrier.wait(timeout=5)
            r = local_client.post(
                RUNS_URL, json=_base_body(dataset_id), headers=local_login.headers
            )
            with results_lock:
                results.append((r.status_code, r.get_json()))

    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=15)

    try:
        assert len(results) == n
        accepted = [body for status, body in results if status == 202]
        rejected = [body for status, body in results if status == 409]
        assert len(accepted) == 1
        assert len(rejected) == n - 1
        for body in rejected:
            detail = body["detail"]
            assert isinstance(detail, dict)
            assert detail["code"] == "training_running"
    finally:
        fake_trainer.release.set()
        for status, body in results:
            if status == 202:
                _wait_job(app, core_database_url, str(body["id"]))


def test_attack_cross_owner_dataset_and_model_return_404(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
) -> None:
    owner_b = login()
    _seed_folder_download(data_dir, owner_b.user_id, model_id="org/only-b")
    ds_b = _import_dataset(client, owner_b)

    owner_a = login()
    _seed_folder_download(data_dir, owner_a.user_id, model_id="org/only-a")
    ds_a = _import_dataset(client, owner_a)

    # User A with User B's datasetId -> 404 training_dataset_not_found
    r_ds = client.post(
        RUNS_URL,
        json=_base_body(ds_b, baseModel="org/only-a"),
        headers=owner_a.headers,
    )
    assert r_ds.status_code == 404
    assert r_ds.get_json()["detail"]["code"] == "training_dataset_not_found"

    # User A with a model folder only User B downloaded -> 404 model_file_not_found
    r_model = client.post(
        RUNS_URL,
        json=_base_body(ds_a, baseModel="org/only-b"),
        headers=owner_a.headers,
    )
    assert r_model.status_code == 404
    assert r_model.get_json()["detail"]["code"] == "model_file_not_found"


@pytest.mark.parametrize(
    ("bad_base_model", "expected_status", "expected_code"),
    [
        ("C:/x", 422, "invalid_model_file"),
        ("org\\name", 422, "invalid_model_file"),
        ("org/..", 422, "invalid_model_file"),
        ("/abs", 422, "invalid_model_file"),
        ("org:x", 422, "invalid_model_file"),
        ("../outside", 422, "invalid_model_file"),
        ("org/name/extra", 422, "invalid_model_kind"),
    ],
)
def test_attack_malicious_base_model_rejected(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    bad_base_model: str,
    expected_status: int,
    expected_code: str,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)

    resp = client.post(
        RUNS_URL,
        json=_base_body(dataset_id, baseModel=bad_base_model),
        headers=session.headers,
    )
    assert resp.status_code == expected_status
    assert resp.get_json()["detail"]["code"] == expected_code


def test_attack_symlink_dataset_outside_data_dir_refused(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    lab_url: str,  # noqa: F811
    tmp_path: Path,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)

    outside = tmp_path / "outside_secret.jsonl"
    outside.write_text('{"prompt": "p", "completion": "c"}\n', encoding="utf-8")

    async def get_rel_path() -> str:
        async with build_lab_sessionmaker(lab_url)() as s:
            ds = await s.scalar(
                select(TrainingDataset).where(
                    TrainingDataset.id == uuid.UUID(dataset_id)
                )
            )
            assert ds is not None
            return ds.path

    rel_path = run(get_rel_path())
    stored_file = data_dir / rel_path
    stored_file.unlink()
    stored_file.symlink_to(outside)

    resp = client.post(RUNS_URL, json=_base_body(dataset_id), headers=session.headers)
    assert resp.status_code == 404
    assert resp.get_json()["detail"]["code"] == "training_dataset_not_found"


def test_finish_success_given_commit_failure_rolls_back_artifact_and_removes_folder(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
    fake_trainer: FakeTrainer,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)

    real_maker = app.extensions["lab_sessionmaker"]

    class _FailingSuccessCommitSession:
        def __init__(self, inner: object) -> None:
            self._inner = inner
            self._saw_succeeded_update = False

        async def __aenter__(self) -> "_FailingSuccessCommitSession":
            await self._inner.__aenter__()  # type: ignore[attr-defined]
            return self

        async def __aexit__(self, exc_type: object, exc: object, tb: object) -> object:
            return await self._inner.__aexit__(exc_type, exc, tb)  # type: ignore[attr-defined]

        async def execute(
            self, stmt: object, *args: object, **kwargs: object
        ) -> object:
            text_stmt = str(stmt)
            if "training_runs" in text_stmt and "adapter_artifact_id" in text_stmt:
                self._saw_succeeded_update = True
            return await self._inner.execute(stmt, *args, **kwargs)  # type: ignore[attr-defined]

        async def commit(self) -> None:
            if self._saw_succeeded_update:
                raise RuntimeError("simulated_commit_failure")
            await self._inner.commit()  # type: ignore[attr-defined]

        def __getattr__(self, name: str) -> object:
            return getattr(self._inner, name)

    def wrapped_maker() -> _FailingSuccessCommitSession:
        return _FailingSuccessCommitSession(real_maker())

    app.extensions["lab_sessionmaker"] = wrapped_maker

    resp = client.post(RUNS_URL, json=_base_body(dataset_id), headers=session.headers)
    assert resp.status_code == 202
    job_id = resp.get_json()["id"]

    finished = _wait_job(app, core_database_url, job_id)
    assert finished["status"] == "failed"

    # Restore maker so normal GETs work
    app.extensions["lab_sessionmaker"] = real_maker
    assert not fake_trainer.output_dirs[0].exists()
    assert client.get(ARTIFACTS_URL).get_json()["total"] == 0


def test_finish_success_given_cancel_during_hashing_marks_cancelled_and_removes_folder(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    session_store: FakeSessionStore,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
    fake_trainer: FakeTrainer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)

    job_id_holder: list[str] = []

    def hash_that_cancels(path: Path) -> object:
        # Cancel the job in Core DB while hashing runs.
        with app.test_client() as local_client:
            local_login = sign_in(local_client, session_store, session.user_id)
            r = local_client.post(
                f"{JOBS_URL}/{job_id_holder[0]}/cancel",
                headers=local_login.headers,
            )
            assert r.status_code == 202
        return real_hash_artifact(path)

    monkeypatch.setattr(runs_service, "hash_artifact", hash_that_cancels)
    fake_trainer.release = threading.Event()

    resp = client.post(RUNS_URL, json=_base_body(dataset_id), headers=session.headers)
    assert resp.status_code == 202
    job_id = resp.get_json()["id"]
    job_id_holder.append(job_id)
    assert fake_trainer.started.wait(timeout=5)
    fake_trainer.release.set()

    finished = _wait_job(app, core_database_url, job_id)
    assert finished["status"] == "cancelled"

    run_item = client.get(RUNS_URL).get_json()["items"][0]
    assert run_item["status"] == "cancelled"
    assert run_item["adapterArtifactId"] is None
    assert not fake_trainer.output_dirs[0].exists()
    assert client.get(ARTIFACTS_URL).get_json()["total"] == 0


def test_start_training_given_invalid_alpha_on_low_vram_returns_422(
    client: FlaskClient,
    login: LoginFactory,
    fake_probe: _FakeProbe,
) -> None:
    session = login()
    fake_probe.free_mb = 1024  # below D4 minimum, and no model/dataset seeded

    resp = client.post(
        RUNS_URL,
        json=_base_body(str(uuid.uuid4()), rank=4, alpha=33),
        headers=session.headers,
    )
    assert resp.status_code == 422
    assert resp.get_json()["detail"]["code"] == "alpha_rank_invalid"


def test_reconcile_status_grace_period_for_not_active_queued_job() -> None:
    t0 = datetime(2026, 12, 4, 12, 0, 0, tzinfo=UTC)
    job_id = uuid.uuid4()
    owner_id = uuid.uuid4()
    machine_id = uuid.uuid4()

    row = TrainingRun(
        id=uuid.uuid4(),
        owner_id=owner_id,
        job_id=job_id,
        base_model="org/m",
        dataset_id=uuid.uuid4(),
        machine_id=machine_id,
        method="qlora",
        rank=16,
        alpha=32,
        learning_rate=0.0002,
        epochs=1,
        batch_size=4,
        max_seq_length=1024,
        max_steps=2,
        seed=42,
        status="queued",
    )
    job = Job(
        id=job_id,
        owner_id=owner_id,
        kind="training",
        machine_id=machine_id,
        status=JobStatus.QUEUED,
        created_at=t0,
    )

    class _InactiveRunner(JobRunner):
        def __init__(self) -> None:
            pass

        def is_active(self, target_job_id: uuid.UUID) -> bool:
            return False

    runner = _InactiveRunner()
    assert runs_service.RESTART_GRACE_S == 30
    assert runs_service._reconcile_status(row, job, runner, now=lambda: t0) == (
        "queued",
        None,
        None,
    )
    assert runs_service._reconcile_status(
        row, job, runner, now=lambda: t0 + timedelta(seconds=31)
    ) == ("failed", "interrupted", "The server restarted during training")


def test_not_active_queued_run_stays_queued_within_grace_and_fails_after_31s(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
    lab_url: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)
    machine_id = uuid.uuid4()
    job_id = uuid.uuid4()
    run_id = uuid.uuid4()

    async def seed_fresh_queued() -> None:
        async with build_core_sessionmaker(core_database_url)() as cs:
            cs.add(
                Job(
                    id=job_id,
                    owner_id=session.user_id,
                    kind="training",
                    machine_id=machine_id,
                    status=JobStatus.QUEUED,
                )
            )
            await cs.commit()
        async with build_lab_sessionmaker(lab_url)() as ls:
            ls.add(
                TrainingRun(
                    id=run_id,
                    owner_id=session.user_id,
                    job_id=job_id,
                    base_model="org/m",
                    dataset_id=uuid.UUID(dataset_id),
                    machine_id=machine_id,
                    method="qlora",
                    rank=16,
                    alpha=32,
                    learning_rate=0.0002,
                    epochs=1,
                    batch_size=4,
                    max_seq_length=1024,
                    max_steps=2,
                    seed=42,
                    status="queued",
                )
            )
            await ls.commit()

    run(seed_fresh_queued())

    # Freshly created (< 30s) not-active queued job stays "queued"
    listed = client.get(RUNS_URL).get_json()["items"]
    assert listed[0]["id"] == str(run_id)
    assert listed[0]["status"] == "queued"
    got = client.get(f"{RUNS_URL}/{run_id}").get_json()
    assert got["status"] == "queued"

    # Same job 31s later becomes failed / interrupted
    monkeypatch.setattr(
        runs_service,
        "_utc_now",
        # margin over the 30 s grace: the database clock may drift from the host's
        lambda: datetime.now(UTC) + timedelta(seconds=45),
    )
    listed_old = client.get(RUNS_URL).get_json()["items"]
    assert listed_old[0]["status"] == "failed"
    assert listed_old[0]["errorCode"] == "interrupted"
    got_old = client.get(f"{RUNS_URL}/{run_id}").get_json()
    assert got_old["status"] == "failed"
    assert got_old["errorCode"] == "interrupted"


def test_finish_success_given_post_commit_log_error_keeps_run_succeeded_with_artifact(
    app: Flask,  # noqa: F811
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    core_database_url: str,
    fake_trainer: FakeTrainer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = login()
    _seed_folder_download(data_dir, session.user_id)
    dataset_id = _import_dataset(client, session)

    real_log = JobContext.log

    def failing_done_log(self: JobContext, line: str) -> None:
        if '"done"' in line:
            raise RuntimeError("simulated_post_commit_log_failure")
        real_log(self, line)

    monkeypatch.setattr(JobContext, "log", failing_done_log)

    resp = client.post(RUNS_URL, json=_base_body(dataset_id), headers=session.headers)
    assert resp.status_code == 202
    job_id = resp.get_json()["id"]

    finished = _wait_job(app, core_database_url, job_id)
    assert finished["status"] == "succeeded"

    run_item = client.get(RUNS_URL).get_json()["items"][0]
    assert run_item["status"] == "succeeded"
    assert run_item["errorCode"] is None
    assert run_item["adapterArtifactId"] is not None
    assert fake_trainer.output_dirs[0].exists()
    assert client.get(ARTIFACTS_URL).get_json()["total"] == 1
