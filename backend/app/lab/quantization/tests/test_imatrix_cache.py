"""P2.6b: dataset files, model fingerprint, DB-backed imatrix cache, route check."""

import hashlib
import json
import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.core.errors import NotFoundError
from app.core.settings import Settings
from app.db.lab import build_lab_sessionmaker
from app.lab.quantization.contract import Estimate, PluginMetadata
from app.lab.quantization.datasets import dataset_hash, resolve_dataset_file
from app.lab.quantization.imatrix import DbImatrixCache, ImatrixKey, source_fingerprint
from app.lab.quantization.models import ImatrixEntry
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

KEY = ImatrixKey("org/m", "d" * 64, "f" * 64)
KEY2 = ImatrixKey("org/other", "e" * 64, "f" * 64)
MTIME_NS = 1_700_000_000_000_000_000
CONTENT = b"imatrix-bytes" * 10


def write_safetensors(path: Path, tensors: int) -> None:
    header = {
        f"t{i}": {"dtype": "F16", "shape": [1], "data_offsets": [0, 0]}
        for i in range(tensors)
    }
    raw = json.dumps(header).encode()
    path.write_bytes(len(raw).to_bytes(8, "little") + raw)


# --- dataset files -----------------------------------------------------------


@pytest.fixture
def datasets(tmp_path: Path) -> Path:
    folder = tmp_path / "datasets"
    folder.mkdir()
    (folder / "wiki.txt").write_text("some calibration text")
    return tmp_path


def test_resolve_dataset_file_given_a_name_returns_the_txt_file_in_datasets(
    datasets: Path,
) -> None:
    assert (
        resolve_dataset_file(datasets, "wiki")
        == (datasets / "datasets" / "wiki.txt").resolve()
    )


def test_resolve_dataset_file_given_a_missing_file_raises_dataset_not_found(
    datasets: Path,
) -> None:
    with pytest.raises(NotFoundError) as caught:
        resolve_dataset_file(datasets, "nope")
    assert caught.value.code == "dataset_not_found"


@pytest.mark.parametrize(
    "name",
    [
        "",
        "../wiki",
        "..\\wiki",
        "/etc/passwd",
        "a/b",
        "wiki.txt/..",
        "x\0y",
        "CON",
        "w:s",
    ],
)
def test_resolve_dataset_file_given_an_unsafe_name_raises_dataset_not_found(
    datasets: Path, name: str
) -> None:
    (datasets / "secret.txt").write_text("outside the datasets folder")
    with pytest.raises(NotFoundError) as caught:
        resolve_dataset_file(datasets, name)
    assert caught.value.code == "dataset_not_found"


def test_resolve_dataset_file_given_a_folder_with_the_name_raises_dataset_not_found(
    datasets: Path,
) -> None:
    (datasets / "datasets" / "folder.txt").mkdir()
    with pytest.raises(NotFoundError):
        resolve_dataset_file(datasets, "folder")


def test_resolve_dataset_file_given_a_symlink_out_of_the_folder_is_refused(
    datasets: Path,
) -> None:
    outside = datasets / "outside.txt"
    outside.write_text("secret")
    try:
        os.symlink(outside, datasets / "datasets" / "link.txt")
    except OSError:
        pytest.skip("symlinks need privileges on this machine")
    with pytest.raises(NotFoundError):
        resolve_dataset_file(datasets, "link")


def test_dataset_hash_is_the_sha256_of_the_content(tmp_path: Path) -> None:
    f = tmp_path / "d.txt"
    f.write_bytes(b"hello" * 100_000)  # more than one read chunk
    assert dataset_hash(f) == hashlib.sha256(b"hello" * 100_000).hexdigest()


# --- model fingerprint -------------------------------------------------------


def make_model(
    folder: Path, tensors: int = 3, names: tuple[str, ...] = ("a", "b")
) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        write_safetensors(folder / f"{name}.safetensors", tensors)
    (folder / "config.json").write_text("{}")
    for weights in folder.glob("*.safetensors"):  # same mtime for every copy
        os.utime(weights, ns=(MTIME_NS, MTIME_NS))
    return folder


def test_source_fingerprint_given_the_same_weights_is_stable_and_hex(
    tmp_path: Path,
) -> None:
    one = source_fingerprint(make_model(tmp_path / "one"))
    assert one == source_fingerprint(tmp_path / "one")
    assert one == source_fingerprint(make_model(tmp_path / "two"))  # same content
    assert len(one) == 64 and int(one, 16) >= 0


def test_source_fingerprint_does_not_depend_on_the_order_files_were_written(
    tmp_path: Path,
) -> None:
    forward = source_fingerprint(make_model(tmp_path / "f", names=("a", "b", "c")))
    backward = source_fingerprint(make_model(tmp_path / "b", names=("c", "b", "a")))
    assert forward == backward


def test_source_fingerprint_changes_when_a_safetensors_header_changes(
    tmp_path: Path,
) -> None:
    folder = make_model(tmp_path / "m")
    before = source_fingerprint(folder)
    write_safetensors(folder / "a.safetensors", 4)  # one more tensor
    assert source_fingerprint(folder) != before


def test_source_fingerprint_changes_when_a_weight_file_changes_size(
    tmp_path: Path,
) -> None:
    folder = make_model(tmp_path / "m")
    before = source_fingerprint(folder)
    with (folder / "a.safetensors").open("ab") as f:
        f.write(b"\0")  # same header, more data
    assert source_fingerprint(folder) != before


def test_source_fingerprint_given_a_folder_without_safetensors_does_not_raise(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "bin"
    folder.mkdir()
    (folder / "pytorch_model.bin").write_bytes(b"x" * 10)
    assert len(source_fingerprint(folder)) == 64
    assert len(source_fingerprint(tmp_path / "does-not-exist")) == 64


def test_source_fingerprint_given_a_broken_safetensors_header_does_not_raise(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "bad"
    folder.mkdir()
    (folder / "m.safetensors").write_bytes(b"\xff" * 20)  # absurd header length
    assert len(source_fingerprint(folder)) == 64


# --- database-backed cache ---------------------------------------------------


@pytest.fixture
def cache_env(lab_url: str, tmp_path: Path) -> tuple[DbImatrixCache, Path, str]:  # noqa: F811
    maker = build_lab_sessionmaker(lab_url)

    async def clean() -> None:
        async with maker() as s:
            await s.execute(text("TRUNCATE imatrix_cache"))
            await s.commit()

    run(clean())
    return DbImatrixCache(maker, tmp_path), tmp_path, lab_url


def produced(tmp_path: Path, content: bytes = CONTENT) -> Path:
    path = tmp_path / f"out-{uuid.uuid4().hex}.dat"
    path.write_bytes(content)
    return path


def test_cache_get_given_an_unknown_key_returns_none(
    cache_env: tuple[DbImatrixCache, Path, str],
) -> None:
    cache, _, _ = cache_env
    assert cache.get(KEY) is None


def test_cache_put_then_get_returns_a_copy_inside_the_data_dir(
    cache_env: tuple[DbImatrixCache, Path, str],
) -> None:
    cache, root, _ = cache_env
    original = produced(root)
    cache.put(KEY, original)
    original.unlink()  # the plugin deletes its own file after the run
    found = cache.get(KEY)
    assert found is not None and found.read_bytes() == CONTENT
    assert found.resolve().is_relative_to((root / "imatrix").resolve())


def test_cache_get_given_another_key_returns_none(
    cache_env: tuple[DbImatrixCache, Path, str],
) -> None:
    cache, root, _ = cache_env
    cache.put(KEY, produced(root))
    for other in (
        ImatrixKey("org/other", KEY.dataset_hash, KEY.source_fingerprint),
        ImatrixKey(KEY.source_model, "0" * 64, KEY.source_fingerprint),
        ImatrixKey(KEY.source_model, KEY.dataset_hash, "0" * 64),
    ):
        assert cache.get(other) is None


def test_cache_put_twice_for_the_same_key_keeps_the_first_file(
    cache_env: tuple[DbImatrixCache, Path, str],
) -> None:
    cache, root, _ = cache_env
    cache.put(KEY, produced(root, b"first"))
    cache.put(KEY, produced(root, b"second"))
    found = cache.get(KEY)
    assert found is not None and found.read_bytes() == b"first"


def test_cache_get_given_a_tampered_file_returns_none_and_forgets_it(
    cache_env: tuple[DbImatrixCache, Path, str],
) -> None:
    cache, root, _ = cache_env
    cache.put(KEY, produced(root))
    found = cache.get(KEY)
    assert found is not None
    found.write_bytes(b"tampered but same size".ljust(len(CONTENT), b"!"))
    assert cache.get(KEY) is None
    assert cache.get(KEY) is None  # the bad entry is gone, not retried
    cache.put(KEY, produced(root))  # and the key can be filled again
    assert cache.get(KEY) is not None


def test_cache_get_given_a_truncated_or_missing_file_returns_none(
    cache_env: tuple[DbImatrixCache, Path, str],
) -> None:
    cache, root, _ = cache_env
    cache.put(KEY, produced(root))
    found = cache.get(KEY)
    assert found is not None
    found.write_bytes(CONTENT[:5])
    assert cache.get(KEY) is None
    cache.put(KEY, produced(root))
    found = cache.get(KEY)
    assert found is not None
    found.unlink()
    assert cache.get(KEY) is None


def test_cache_get_given_a_row_that_points_outside_the_cache_returns_none(
    cache_env: tuple[DbImatrixCache, Path, str],
) -> None:
    cache, root, url = cache_env
    escape = root / "escape.dat"
    escape.write_bytes(CONTENT)
    digest = hashlib.sha256(CONTENT).hexdigest()

    async def insert() -> None:
        async with build_lab_sessionmaker(url)() as s:
            await s.execute(
                text(
                    "INSERT INTO imatrix_cache (id, source_model, dataset_hash,"
                    " source_fingerprint, path, size_bytes, sha256)"
                    " VALUES (:id, :m, :d, :f, :p, :n, :h)"
                ),
                {
                    "id": uuid.uuid4(),
                    "m": KEY.source_model,
                    "d": KEY.dataset_hash,
                    "f": KEY.source_fingerprint,
                    "p": "../escape.dat",
                    "n": len(CONTENT),
                    "h": digest,
                },
            )
            await s.commit()

    run(insert())
    assert cache.get(KEY) is None  # right size and hash, still refused


# --- route: the dataset is checked before the job starts ---------------------


class OptionalCalibrationQuantizer(FakeQuantizer):
    metadata = PluginMetadata("fake", frozenset({"Q4_K_M"}), "optional", "cpu", 1)

    def estimate(self, recipe: Recipe) -> Estimate:
        return Estimate(size_bytes=5, seconds=1)


@pytest.fixture
def app(  # noqa: F811
    core_database_url: str,
    lab_url: str,  # noqa: F811
    data_dir: Path,  # noqa: F811
    session_store: FakeSessionStore,
    mailer: FakeMailer,
) -> Iterator[Flask]:
    (data_dir / "datasets").mkdir()
    (data_dir / "datasets" / "wiki.txt").write_text("calibration text")
    plugins = PluginRegistry()
    plugins.register(OptionalCalibrationQuantizer(data_dir / "artifacts"))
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


def test_start_given_an_unknown_dataset_returns_404_before_any_job_starts(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    body = {**BODY, "engine": "llama.cpp", "calibrationDataset": "nope"}
    response = client.post(START, json=body, headers=session.headers)
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "dataset_not_found"


def test_start_given_an_unsafe_dataset_name_returns_404(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    body = {**BODY, "engine": "llama.cpp", "calibrationDataset": "../wiki"}
    response = client.post(START, json=body, headers=session.headers)
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "dataset_not_found"


def test_start_given_an_existing_dataset_returns_202(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    body = {**BODY, "engine": "llama.cpp", "calibrationDataset": "wiki"}
    assert client.post(START, json=body, headers=session.headers).status_code == 202


# --- review fixes ------------------------------------------------------------


def test_source_fingerprint_changes_when_a_weight_file_is_rewritten(
    tmp_path: Path,
) -> None:
    folder = make_model(tmp_path / "m")
    before = source_fingerprint(folder)
    later = MTIME_NS + 10**9  # one second: NTFS keeps 100 ns steps
    os.utime(folder / "a.safetensors", ns=(later, later))
    assert source_fingerprint(folder) != before


def test_cache_put_given_the_same_content_under_two_keys_shares_one_file(
    cache_env: tuple[DbImatrixCache, Path, str],
) -> None:
    cache, root, _ = cache_env
    cache.put(KEY, produced(root))
    cache.put(KEY2, produced(root))
    first, second = cache.get(KEY), cache.get(KEY2)
    assert first is not None and first == second
    assert [p.name for p in (root / "imatrix").iterdir()] == [first.name]


def test_cache_get_given_a_bad_shared_file_keeps_it_while_another_row_uses_it(
    cache_env: tuple[DbImatrixCache, Path, str],
) -> None:
    cache, root, _ = cache_env
    cache.put(KEY, produced(root))
    cache.put(KEY2, produced(root))
    shared = cache.get(KEY)
    assert shared is not None
    shared.write_bytes(CONTENT[:5])
    assert cache.get(KEY) is None
    assert shared.exists()  # KEY2 still points at it
    assert cache.get(KEY2) is None
    assert not shared.exists()  # no row left: the file goes too


def test_cache_get_given_a_row_with_a_nul_in_the_path_returns_none(
    cache_env: tuple[DbImatrixCache, Path, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    cache, _, _ = cache_env
    row = ImatrixEntry(
        id=uuid.uuid4(),
        source_model=KEY.source_model,
        dataset_hash=KEY.dataset_hash,
        source_fingerprint=KEY.source_fingerprint,
        path="imatrix/a\0b.dat",  # PostgreSQL text cannot hold NUL: fake the read
        size_bytes=len(CONTENT),
        sha256=hashlib.sha256(CONTENT).hexdigest(),
    )

    async def find(session: object, key: ImatrixKey) -> ImatrixEntry:
        return row

    monkeypatch.setattr(DbImatrixCache, "_find", staticmethod(find))
    assert cache.get(KEY) is None
