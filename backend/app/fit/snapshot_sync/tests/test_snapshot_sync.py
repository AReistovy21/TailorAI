"""Snapshot sync: immutable DuckDB snapshots with id, date and SHA-256."""

import hashlib
import socket
import urllib.request
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from app.core.settings import DEFAULT_FIT_GPU_CATALOG_PATH
from app.fit.cloud_prices.schemas import GpuPrice, PriceResult, SourceFailure
from app.fit.hf_connector.schemas import ModelMetadata, SyncFailure, SyncResult
from app.fit.recommend.gpu_catalog import GpuCatalog
from app.fit.recommend.snapshot import DuckDbSnapshotStore
from app.fit.snapshot_sync.service import (
    SyncOutcome,
    load_snapshot,
    run_sync,
    write_snapshot,
)

CATALOG = GpuCatalog.load(DEFAULT_FIT_GPU_CATALOG_PATH)
NOW = datetime(2026, 11, 17, 3, 0, tzinfo=UTC)
GIB = 1024**3
MODEL = ModelMetadata(
    model_id="org/llama-8b",
    num_hidden_layers=32,
    num_key_value_heads=8,
    head_dim=128,
    max_position_embeddings=131072,
    weights_bytes=16 * GIB,
    license="llama3",
    gated=False,
    supports_tool_calling=True,
    tokenizer_class=None,
    tokenizer_model_max_length=None,
)
HUB = SyncResult(models=[MODEL])
ENGINES = {"org/llama-8b": "vllm"}
PRICES = PriceResult(prices=[GpuPrice("l4", 1, Decimal("0.4300"), 3)])


def _sync(tmp_path: Path, snapshot_id: str, **overrides: object) -> SyncOutcome:
    args: dict[str, object] = {
        "hub": HUB,
        "engines": ENGINES,
        "prices": PRICES,
        "catalog": CATALOG,
        "directory": tmp_path / "snapshots",
        "active_path": tmp_path / "active.duckdb",
        "snapshot_id": snapshot_id,
        "created_at": NOW,
    }
    return run_sync(**{**args, **overrides})  # type: ignore[arg-type]  # overrides are test-controlled


def test_run_sync_given_valid_sources_writes_record_with_sha256_and_activates(
    tmp_path: Path,
) -> None:
    outcome = _sync(tmp_path, "s1")

    record = outcome.record
    assert record is not None
    assert record.snapshot_id == "s1"
    assert record.created_at == NOW
    file_bytes = (tmp_path / "snapshots" / "s1.duckdb").read_bytes()
    assert record.snapshot_hash == hashlib.sha256(file_bytes).hexdigest()
    active = DuckDbSnapshotStore(tmp_path / "active.duckdb").load()
    assert active.snapshot_hash == record.snapshot_hash


def test_load_snapshot_given_stored_id_returns_models_and_priced_offers(
    tmp_path: Path,
) -> None:
    _sync(tmp_path, "s1")

    snapshot = load_snapshot(tmp_path / "snapshots", "s1")

    (variant,) = snapshot.variants
    assert variant.model_id == "org/llama-8b"
    assert variant.engine == "vllm"
    assert variant.weights_gb == 16.0
    assert variant.kv_cache_bytes_per_token == 2 * 32 * 8 * 128 * 2
    assert [(o.gpu_id, o.gpu_count) for o in snapshot.offers] == [("l4", 1)]


def test_load_snapshot_given_network_down_still_reads_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _sync(tmp_path, "s1")

    def no_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("the engine must not use the network")

    monkeypatch.setattr(urllib.request, "urlopen", no_network)
    monkeypatch.setattr(socket.socket, "connect", no_network)

    assert load_snapshot(tmp_path / "snapshots", "s1").variants


@pytest.mark.parametrize(
    "overrides",
    [
        {"hub": SyncResult(models=[MODEL], failures=[SyncFailure("x", "c", "m")])},
        {
            "prices": PriceResult(
                prices=PRICES.prices, failures=[SourceFailure("v", "m")]
            )
        },
        {"prices": PriceResult()},
        {"hub": SyncResult()},
        {"engines": {}},
    ],
)
def test_run_sync_given_source_problem_keeps_the_previous_snapshot(
    tmp_path: Path, overrides: dict[str, object]
) -> None:
    _sync(tmp_path, "s1")
    active = tmp_path / "active.duckdb"
    before = active.read_bytes()

    outcome = _sync(tmp_path, "s2", **overrides)

    assert outcome.record is None
    assert outcome.kept_previous_reason
    assert active.read_bytes() == before
    assert not (tmp_path / "snapshots" / "s2.duckdb").exists()


def test_write_snapshot_given_existing_id_never_replaces_it(tmp_path: Path) -> None:
    _sync(tmp_path, "s1")
    path = tmp_path / "snapshots" / "s1.duckdb"
    before = path.read_bytes()

    with pytest.raises(FileExistsError):
        write_snapshot(
            tmp_path / "snapshots", "s1", NOW, CATALOG, [MODEL], ENGINES, PRICES
        )

    assert path.read_bytes() == before
