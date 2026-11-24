"""P1.21: download a whole model folder (safetensors, config, tokenizer) as one job."""

import hashlib
import io
import json
import logging
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import IO

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.jobs.runner import JobFailure
from app.lab.downloads import service
from app.lab.downloads.domain import DownloadRecord
from app.lab.downloads.store import DownloadStore
from app.lab.hf_connector.client import JsonObject
from conftest import Login, LoginFactory

URL = "/api/lab/models/downloads"
CONTRACT = Path(__file__).resolve().parents[5] / "contracts" / "P01.6.openapi.json"

WEIGHTS = b"w" * 700
CONFIG = b'{"model_type": "gpt2"}'
TOKENIZER = b'{"version": "1.0"}'
FILES = {
    "model.safetensors": WEIGHTS,
    "config.json": CONFIG,
    "tokenizer.json": TOKENIZER,
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git_sha1(data: bytes) -> str:
    """The id git (and the Hub's `blobId`) gives a file: sha1 of header + bytes."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324  # git's id, not a password hash


def _manifest(files: dict[str, bytes]) -> str:
    """Hand-made: one `<sha256>  <name>` line per file, sorted by name."""
    lines = "".join(f"{_sha256(files[n])}  {n}\n" for n in sorted(files))
    return hashlib.sha256(lines.encode()).hexdigest()


def _lfs(name: str, data: bytes, sha: str | None = None) -> JsonObject:
    lfs: JsonObject = {"size": len(data), "sha256": sha or _sha256(data)}
    return {"rfilename": name, "size": len(data), "blobId": "0" * 40, "lfs": lfs}


def _git(name: str, data: bytes, blob: str | None = None) -> JsonObject:
    return {"rfilename": name, "size": len(data), "blobId": blob or _git_sha1(data)}


def _siblings() -> list[JsonObject]:
    return [
        _lfs("model.safetensors", WEIGHTS),
        _git("config.json", CONFIG),
        _git("tokenizer.json", TOKENIZER),
        _git("README.md", b"# readme"),
        _lfs("pytorch_model.bin", b"b" * 50),
        _lfs("onnx/model.onnx", b"o" * 50),
        _lfs("../../evil.safetensors", b"e" * 50),
        _git("/etc/passwd.json", b"p" * 5),
    ]


class FolderHub:
    def __init__(
        self,
        siblings: list[JsonObject] | None = None,
        gate: threading.Event | None = None,
    ) -> None:
        self.info: JsonObject = {"gated": False, "siblings": siblings or _siblings()}
        self.gate = gate
        self.opened: list[str] = []

    def model_info(self, model_id: str) -> JsonObject:
        return self.info

    def get_json_file(self, model_id: str, filename: str) -> JsonObject | None:
        return None

    def open_file(self, model_id: str, file_name: str) -> IO[bytes]:
        if self.gate is not None:
            self.gate.wait(5)
        self.opened.append(file_name)
        return io.BytesIO(FILES.get(file_name, b"other"))


@pytest.fixture
def data_dir(app: Flask, tmp_path: Path) -> Path:
    app.extensions["lab_data_dir"] = tmp_path
    return tmp_path


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


def _start(
    client: FlaskClient, owner: Login, **body: object
) -> tuple[int, dict[str, object]]:
    payload = {"modelId": "org/name", "kind": "folder", **body}
    response = client.post(URL, json=payload, headers=owner.headers)
    return response.status_code, response.get_json()


def _wait_final(client: FlaskClient, job_id: str) -> dict[str, object]:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        body: dict[str, object] = client.get(f"{URL}/{job_id}").get_json()
        if body["status"] in ("succeeded", "failed", "cancelled"):
            return body
        time.sleep(0.05)
    raise AssertionError("download did not finish")


def _files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.is_file())


# --- API ---------------------------------------------------------------------


def test_start_folder_download_given_a_safetensors_repo_installs_only_the_needed_files(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FolderHub()

    status, job = _start(client, owner)

    assert status == 202
    assert job["kind"] == "model_download"
    result = _wait_final(client, str(job["id"]))
    assert result == {
        "id": job["id"],
        "modelId": "org/name",
        "fileName": "",
        "kind": "folder",
        "sizeBytes": sum(len(d) for d in FILES.values()),
        "sha256": _manifest(FILES),
        "status": "succeeded",
    }
    folder = data_dir / "models" / "org" / "name"
    assert _files(data_dir / "models") == sorted(folder / n for n in FILES)
    assert all((folder / n).read_bytes() == d for n, d in FILES.items())


def test_start_folder_download_given_a_wrong_sha256_on_one_file_fails_leaving_nothing(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    siblings = _siblings()
    siblings[0] = _lfs("model.safetensors", WEIGHTS, sha="f" * 64)
    app.extensions["lab_hub_client"] = FolderHub(siblings)

    _, job = _start(client, owner)

    result = _wait_final(client, str(job["id"]))
    assert result["status"] == "failed"
    assert result["sha256"] is None
    assert _files(data_dir / "models") == []


def test_start_folder_download_given_a_wrong_git_hash_on_a_small_file_fails(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    siblings = _siblings()
    siblings[1] = _git("config.json", CONFIG, blob="a" * 40)
    app.extensions["lab_hub_client"] = FolderHub(siblings)

    _, job = _start(client, owner)

    assert _wait_final(client, str(job["id"]))["status"] == "failed"
    assert _files(data_dir / "models") == []


@pytest.mark.parametrize(
    "name", ["..\\evil.json", "con:fig.json", "a\0.json", "C:x.safetensors"]
)
def test_start_folder_download_given_an_unsafe_hub_file_name_returns_404(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path, name: str
) -> None:
    hub = FolderHub([*_siblings(), _git(name, b"x")])
    app.extensions["lab_hub_client"] = hub

    status, body = _start(client, owner)

    assert status == 404
    assert body["detail"]["code"] == "weight_file_not_found"  # type: ignore[index]
    assert hub.opened == []


def test_start_folder_download_given_a_traversal_in_a_nested_name_never_writes_it(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    hub = FolderHub()  # holds `../../evil.safetensors`, `/etc/passwd.json`, `onnx/...`
    app.extensions["lab_hub_client"] = hub

    _, job = _start(client, owner)

    assert _wait_final(client, str(job["id"]))["status"] == "succeeded"
    assert sorted(hub.opened) == sorted(FILES)
    assert [p.name for p in _files(data_dir)] == sorted(
        [*FILES, f"{job['id']}.json"]
    )  # the three files and the download record, nothing else anywhere


def test_start_folder_download_given_no_safetensors_returns_404(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FolderHub(
        [_git("config.json", CONFIG), _lfs("model.gguf", WEIGHTS)]
    )

    status, body = _start(client, owner)

    assert status == 404
    assert body["detail"]["code"] == "weight_file_not_found"  # type: ignore[index]


def test_start_folder_download_given_no_config_returns_404(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FolderHub([_lfs("model.safetensors", WEIGHTS)])

    status, body = _start(client, owner)

    assert status == 404
    assert body["detail"]["code"] == "weight_file_not_found"  # type: ignore[index]


@pytest.mark.parametrize(
    "broken",
    [
        {"rfilename": "config.json", "size": len(CONFIG)},  # no blobId
        {"rfilename": "config.json", "size": len(CONFIG), "blobId": "zz"},
        {"rfilename": "model.safetensors", "size": 7, "lfs": {"size": 7}},
    ],
)
def test_start_folder_download_given_a_file_without_a_hub_hash_returns_422(
    app: Flask,
    client: FlaskClient,
    owner: Login,
    data_dir: Path,
    broken: JsonObject,
) -> None:
    siblings = [s for s in _siblings() if s["rfilename"] != broken["rfilename"]]
    app.extensions["lab_hub_client"] = FolderHub([*siblings, broken])

    status, body = _start(client, owner)

    assert status == 422
    assert body["detail"]["code"] == "hash_unavailable"  # type: ignore[index]


@pytest.mark.parametrize(
    "payload",
    [
        {"modelId": "org/name", "kind": "folder", "fileName": "model.safetensors"},
        {"modelId": "org/name", "kind": "zip"},
        {"modelId": "org/name", "kind": "file"},  # a file download needs fileName
        {"modelId": "org", "kind": "folder"},
    ],
)
def test_start_folder_download_given_invalid_body_returns_422(
    app: Flask,
    client: FlaskClient,
    owner: Login,
    data_dir: Path,
    payload: dict[str, object],
) -> None:
    app.extensions["lab_hub_client"] = FolderHub()

    assert client.post(URL, json=payload, headers=owner.headers).status_code == 422


def test_start_folder_download_given_the_same_folder_already_running_returns_409(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    gate = threading.Event()
    app.extensions["lab_hub_client"] = FolderHub(gate=gate)
    try:
        status, first = _start(client, owner)
        assert status == 202

        status, body = _start(client, owner)

        assert status == 409
        assert body["detail"]["code"] == "download_already_running"  # type: ignore[index]
    finally:
        gate.set()
    assert _wait_final(client, str(first["id"]))["status"] == "succeeded"


def test_cancel_folder_download_given_a_running_job_installs_nothing(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    gate = threading.Event()
    app.extensions["lab_hub_client"] = FolderHub(gate=gate)
    _, job = _start(client, owner)
    try:
        cancel = client.post(f"/api/lab/jobs/{job['id']}/cancel", headers=owner.headers)
        assert cancel.status_code == 202
    finally:
        gate.set()

    assert _wait_final(client, str(job["id"]))["status"] == "cancelled"
    runner = app.extensions["jobs_runner"]
    deadline = time.monotonic() + 10
    while runner.is_active(uuid.UUID(str(job["id"]))) and time.monotonic() < deadline:
        time.sleep(0.05)  # the worker notices the cancel at its next check
    assert _files(data_dir / "models") == []
    assert client.get(URL).get_json() == {"items": [], "total": 0}


def test_get_folder_download_given_another_users_job_returns_404(
    app: Flask, client: FlaskClient, login: LoginFactory, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FolderHub()
    _, job = _start(client, login())
    _wait_final(client, str(job["id"]))
    login()  # a second user takes over the same client

    response = client.get(f"{URL}/{job['id']}")

    assert response.status_code == 404
    assert client.get(URL).get_json() == {"items": [], "total": 0}


def test_list_downloads_given_a_file_and_a_folder_says_which_is_which(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    app.extensions["lab_hub_client"] = FolderHub()
    _, folder = _start(client, owner)
    _wait_final(client, str(folder["id"]))
    _, file = _start(client, owner, kind="file", fileName="model.safetensors")
    _wait_final(client, str(file["id"]))

    items = client.get(URL).get_json()["items"]

    assert [(i["id"], i["kind"], i["fileName"]) for i in items] == [
        (file["id"], "file", "model.safetensors"),
        (folder["id"], "folder", ""),
    ]


# --- contract ----------------------------------------------------------------


def test_contract_p01_6_describes_folder_downloads() -> None:
    schemas = json.loads(CONTRACT.read_text(encoding="utf-8"))["components"]["schemas"]
    create, read = schemas["ModelDownloadCreate"], schemas["ModelDownloadRead"]

    assert create["properties"]["kind"]["enum"] == ["file", "folder"]
    assert create["properties"]["kind"]["default"] == "file"
    assert "fileName" not in create["required"]
    assert read["properties"]["kind"]["enum"] == ["file", "folder"]
    assert "kind" in read["required"]


def test_folder_download_response_matches_the_contract_shape(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    read = json.loads(CONTRACT.read_text(encoding="utf-8"))["components"]["schemas"][
        "ModelDownloadRead"
    ]
    app.extensions["lab_hub_client"] = FolderHub()
    _, job = _start(client, owner)

    body = _wait_final(client, str(job["id"]))

    assert set(body) == set(read["properties"])
    assert set(read["required"]) <= set(body)


# --- the job itself ----------------------------------------------------------


class FakeCtx:
    def __init__(self, cancel_after_reads: int | None = None) -> None:
        self.job_id = uuid.uuid4()
        self.logs: list[str] = []
        self.progress: list[int] = []
        self.speeds: list[tuple[int | None, int | None]] = []
        self.reads = 0
        self.cancel_after_reads = cancel_after_reads

    def log(self, line: str) -> None:
        self.logs.append(line)

    def set_progress(
        self,
        percent: int,
        message: str | None = None,
        bytes_per_second: int | None = None,
        eta_seconds: int | None = None,
    ) -> None:
        self.progress.append(percent)
        self.speeds.append((bytes_per_second, eta_seconds))

    def is_cancelled(self) -> bool:
        return (
            self.cancel_after_reads is not None
            and self.reads >= self.cancel_after_reads
        )


class CountingSource:
    def __init__(self, ctx: FakeCtx) -> None:
        self.ctx = ctx

    def open_file(self, model_id: str, file_name: str) -> IO[bytes]:
        ctx = self.ctx

        class Stream(io.BytesIO):
            def read(self, size: int | None = -1) -> bytes:
                ctx.reads += 1
                return super().read(size)

        return Stream(FILES[file_name])


def _run(ctx: FakeCtx, root: Path, **kwargs: object) -> str | None:
    plan = service.plan_folder(FolderHub(), root, "org/name")
    return service.run_folder_download(
        ctx,
        plan,
        CountingSource(ctx),
        DownloadStore(root.parent),
        chunk_size=100,
        check_interval_s=0.0,
        **kwargs,  # type: ignore[arg-type]  # test helper
    )


def test_run_folder_download_given_good_files_returns_the_manifest_hash(
    tmp_path: Path,
) -> None:
    ctx = FakeCtx()

    manifest = _run(ctx, tmp_path / "models")

    assert manifest == _manifest(FILES)
    assert ctx.progress == sorted(ctx.progress)
    assert ctx.progress[-1] == 100
    assert all(str(tmp_path) not in line for line in ctx.logs)


def test_run_folder_download_given_cancel_mid_way_returns_none_and_leaves_nothing(
    tmp_path: Path,
) -> None:
    ctx = FakeCtx(cancel_after_reads=3)

    assert _run(ctx, tmp_path / "models") is None
    assert _files(tmp_path) == []


def test_run_folder_download_given_a_failing_later_file_keeps_the_previous_good_copy(
    tmp_path: Path,
) -> None:
    root = tmp_path / "models"
    old = root / "org" / "name" / "model.safetensors"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"older good copy")
    siblings = _siblings()
    siblings[2] = _git("tokenizer.json", TOKENIZER, blob="b" * 40)
    plan = service.plan_folder(FolderHub(siblings), root, "org/name")
    ctx = FakeCtx()

    with pytest.raises(JobFailure) as caught:
        service.run_folder_download(
            ctx, plan, CountingSource(ctx), DownloadStore(tmp_path), chunk_size=100
        )

    assert caught.value.code == "sha256_mismatch"
    assert _files(tmp_path) == [old]
    assert old.read_bytes() == b"older good copy"


def test_run_folder_download_given_too_little_disk_fails_before_any_read(
    tmp_path: Path,
) -> None:
    ctx = FakeCtx()

    with pytest.raises(JobFailure) as caught:
        _run(ctx, tmp_path / "models", disk_free=lambda _path: 10)

    assert caught.value.code == "disk_full"
    assert ctx.reads == 0


def test_run_folder_download_given_the_folder_turned_into_a_symlink_out_fails(
    tmp_path: Path,
) -> None:
    root, outside = tmp_path / "models", tmp_path / "outside"
    plan = service.plan_folder(FolderHub(), root, "org/name")
    (root / "org").mkdir(parents=True)
    outside.mkdir()
    try:
        (root / "org" / "name").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("this account cannot create symbolic links")
    ctx = FakeCtx()

    with pytest.raises(JobFailure) as caught:
        service.run_folder_download(
            ctx, plan, CountingSource(ctx), DownloadStore(tmp_path)
        )

    assert caught.value.code == "unsafe_path"
    assert ctx.reads == 0
    assert _files(outside) == []


@pytest.mark.parametrize("model_id", ["../name", "org/..", "./name"])
def test_start_folder_download_given_a_traversal_in_the_model_id_returns_404(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path, model_id: str
) -> None:
    hub = FolderHub()
    app.extensions["lab_hub_client"] = hub

    status, body = _start(client, owner, modelId=model_id)

    assert status == 404
    assert body["detail"]["code"] == "weight_file_not_found"  # type: ignore[index]
    assert hub.opened == []


# --- P1.21 hardening (security review) ---------------------------------------

OWNER = uuid.uuid4()
OLD_SIZE = 123


def _finished_record(store: DownloadStore) -> None:
    store.write(
        DownloadRecord(
            job_id=str(uuid.uuid4()),
            owner_id=str(OWNER),
            model_id="org/name",
            file_name="",
            size_bytes=OLD_SIZE,
            sha256="c" * 64,
            kind="folder",
        )
    )


def _block_install(root: Path) -> Path:
    """A folder where the third file must go: its `replace` fails on every OS."""
    blocker = root / "org" / "name" / "tokenizer.json"
    blocker.mkdir(parents=True)
    (blocker / "keep").write_bytes(b"x")
    return blocker


def test_run_folder_download_given_a_failed_install_raises_install_failed(
    tmp_path: Path,
) -> None:
    _block_install(tmp_path / "models")

    with pytest.raises(JobFailure) as caught:
        _run(FakeCtx(), tmp_path / "models")

    assert caught.value.code == "install_failed"
    assert str(tmp_path) not in str(caught.value)
    assert not [p for p in _files(tmp_path) if p.name.endswith(".part")]


def test_run_folder_download_given_a_failed_install_the_old_record_is_refused(
    tmp_path: Path,
) -> None:
    store = DownloadStore(tmp_path)
    _finished_record(store)
    _block_install(tmp_path / "models")
    assert service.finished_folder_size(store, OWNER, "org/name") == OLD_SIZE

    with pytest.raises(JobFailure):
        _run(FakeCtx(), tmp_path / "models")  # two files replaced, the third not

    assert service.finished_folder_size(store, OWNER, "org/name") is None


def test_run_folder_download_given_a_later_full_install_accepts_the_folder_again(
    tmp_path: Path,
) -> None:
    store = DownloadStore(tmp_path)
    _finished_record(store)
    blocker = _block_install(tmp_path / "models")
    with pytest.raises(JobFailure):
        _run(FakeCtx(), tmp_path / "models")
    shutil.rmtree(blocker)

    assert _run(FakeCtx(), tmp_path / "models") == _manifest(FILES)

    assert service.finished_folder_size(store, OWNER, "org/name") == OLD_SIZE


def test_run_folder_download_given_a_symlinked_org_creates_nothing_outside(
    tmp_path: Path,
) -> None:
    root, outside = tmp_path / "models", tmp_path / "outside"
    plan = service.plan_folder(FolderHub(), root, "org/name")
    root.mkdir()
    outside.mkdir()
    try:
        (root / "org").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("this account cannot create symbolic links")
    ctx = FakeCtx()

    with pytest.raises(JobFailure) as caught:
        service.run_folder_download(
            ctx, plan, CountingSource(ctx), DownloadStore(tmp_path)
        )

    assert caught.value.code == "unsafe_path"
    assert list(outside.iterdir()) == []  # not even the `name` folder


def test_start_folder_download_given_names_that_collide_ignoring_case_returns_404(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    hub = FolderHub([*_siblings(), _git("Config.json", CONFIG)])
    app.extensions["lab_hub_client"] = hub

    status, body = _start(client, owner)

    assert status == 404
    assert body["detail"]["code"] == "weight_file_not_found"  # type: ignore[index]
    assert hub.opened == []


@pytest.mark.parametrize("name", ["CON.json", "nul.safetensors", "AUX.json"])
def test_start_folder_download_given_a_windows_device_name_returns_404(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path, name: str
) -> None:
    hub = FolderHub([*_siblings(), _git(name, b"x")])
    app.extensions["lab_hub_client"] = hub

    status, body = _start(client, owner)

    assert status == 404
    assert body["detail"]["code"] == "weight_file_not_found"  # type: ignore[index]
    assert hub.opened == []


def _extra(count: int) -> list[JsonObject]:
    return [_git(f"extra{i}.json", b"{}") for i in range(count)]


def test_plan_folder_given_exactly_the_file_limit_accepts_it(tmp_path: Path) -> None:
    siblings = [*_siblings(), *_extra(service.MAX_FOLDER_FILES - len(FILES))]

    plan = service.plan_folder(FolderHub(siblings), tmp_path, "org/name")

    assert len(plan.files) == service.MAX_FOLDER_FILES == 1000


def test_start_folder_download_given_more_files_than_the_limit_returns_404(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    siblings = [*_siblings(), *_extra(service.MAX_FOLDER_FILES - len(FILES) + 1)]
    hub = FolderHub(siblings)
    app.extensions["lab_hub_client"] = hub

    status, body = _start(client, owner)

    assert status == 404
    assert body["detail"]["code"] == "weight_file_not_found"  # type: ignore[index]
    assert hub.opened == []


def test_start_folder_download_given_an_empty_lfs_field_never_uses_the_blob_id(
    app: Flask, client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    # The blobId even matches the bytes: an LFS file must still have its SHA-256.
    lfs_without_hash: JsonObject = {
        "rfilename": "model.safetensors",
        "size": len(WEIGHTS),
        "blobId": _git_sha1(WEIGHTS),
        "lfs": {},
    }
    siblings = [lfs_without_hash, *_siblings()[1:]]
    hub = FolderHub(siblings)
    app.extensions["lab_hub_client"] = hub

    status, body = _start(client, owner)

    assert status == 422
    assert body["detail"]["code"] == "hash_unavailable"  # type: ignore[index]
    assert hub.opened == []


def test_finished_folder_size_given_corrupt_records_skips_them_and_logs_no_path(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    store = DownloadStore(tmp_path)
    _finished_record(store)
    (tmp_path / "downloads" / "0-broken.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "downloads" / "0-alien.json").write_text('{"x": 1}', encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        size = service.finished_folder_size(store, OWNER, "org/name")

    assert size == OLD_SIZE
    assert len(caplog.records) == 2
    assert all(str(tmp_path) not in r.getMessage() for r in caplog.records)
    assert all("broken" not in r.getMessage() for r in caplog.records)
