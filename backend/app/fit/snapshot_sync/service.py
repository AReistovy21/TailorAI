"""Consolidates catalog, model metadata and median prices into an immutable snapshot."""

import json
import logging
import os
import shutil
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import duckdb

from app.fit.cloud_prices.schemas import PriceResult
from app.fit.hf_connector.schemas import ModelMetadata, SyncResult
from app.fit.recommend.gpu_catalog import GpuCatalog
from app.fit.recommend.snapshot import DuckDbSnapshotStore, Snapshot

logger = logging.getLogger(__name__)

BYTES_PER_GB = 1024**3
KV_BYTES_PER_VALUE = 2  # fp16 keys and values
# The Hub exposes the repository weights as stored, not a chosen quantization.
NATIVE_QUANTIZATION = "native"
PRICE_PROVIDER = "median"
PRICE_CURRENCY = "USD"

SCHEMA = """
CREATE TABLE snapshot_meta (snapshot_id VARCHAR, created_at TIMESTAMPTZ);
CREATE TABLE models (model_id VARCHAR PRIMARY KEY, name VARCHAR, license VARCHAR,
    tool_calling BOOLEAN, engine VARCHAR, kv_cache_bytes_per_token BIGINT);
CREATE TABLE model_quantizations (model_id VARCHAR, quantization VARCHAR,
    weights_gb DOUBLE);
CREATE TABLE gpus (gpu_id VARCHAR PRIMARY KEY, name VARCHAR, vram_gb DOUBLE);
CREATE TABLE price_list (gpu_id VARCHAR, gpu_count INTEGER, provider VARCHAR,
    hourly_price DECIMAL(12, 4), currency VARCHAR);
"""


@dataclass(frozen=True)
class SnapshotRecord:
    """Identity of one snapshot; the hash is the SHA-256 of its file."""

    snapshot_id: str
    created_at: datetime
    snapshot_hash: str


@dataclass(frozen=True)
class SyncOutcome:
    """Whether a new snapshot became active, or why the previous one was kept."""

    record: SnapshotRecord | None
    kept_previous_reason: str | None = None


def run_sync(
    *,
    hub: SyncResult,
    engines: Mapping[str, str],
    prices: PriceResult,
    catalog: GpuCatalog,
    directory: Path,
    active_path: Path,
    snapshot_id: str,
    created_at: datetime,
) -> SyncOutcome:
    """Write a new snapshot and make it active; on any source problem keep the old one.

    `directory` keeps every snapshot, `active_path` is the file the engine reads.
    """
    problem = _source_problem(hub, engines, prices)
    if problem is not None:
        logger.warning("Snapshot sync kept the previous snapshot: %s", problem)
        return SyncOutcome(record=None, kept_previous_reason=problem)
    record = write_snapshot(
        directory, snapshot_id, created_at, catalog, hub.models, engines, prices
    )
    _activate(directory / f"{snapshot_id}.duckdb", active_path)
    return SyncOutcome(record=record)


def write_snapshot(
    directory: Path,
    snapshot_id: str,
    created_at: datetime,
    catalog: GpuCatalog,
    models: list[ModelMetadata],
    engines: Mapping[str, str],
    prices: PriceResult,
) -> SnapshotRecord:
    """Write `<snapshot_id>.duckdb` and its record; an existing id is never replaced."""
    final = directory / f"{snapshot_id}.duckdb"
    if final.exists():
        raise FileExistsError(f"snapshot {snapshot_id} already exists")
    directory.mkdir(parents=True, exist_ok=True)
    partial = directory / f"{snapshot_id}.partial"
    with duckdb.connect(str(partial)) as connection:
        connection.execute(SCHEMA)
        connection.execute(
            "INSERT INTO snapshot_meta VALUES (?, ?)", [snapshot_id, created_at]
        )
        _insert_catalog(connection, catalog, models, engines, prices)
    os.replace(partial, final)
    snapshot_hash = DuckDbSnapshotStore(final).load().snapshot_hash
    record = SnapshotRecord(snapshot_id, created_at, snapshot_hash)
    (directory / f"{snapshot_id}.json").write_text(
        json.dumps(asdict(record), default=str), encoding="utf-8"
    )
    return record


def load_snapshot(directory: Path, snapshot_id: str) -> Snapshot:
    """Read one stored snapshot from its file only; it never touches the network."""
    return DuckDbSnapshotStore(directory / f"{snapshot_id}.duckdb").load()


def _source_problem(
    hub: SyncResult, engines: Mapping[str, str], prices: PriceResult
) -> str | None:
    if hub.failures or prices.failures:
        return "an external source failed"
    if not hub.models or not prices.prices:
        return "an external source returned no data"
    missing = [m.model_id for m in hub.models if m.model_id not in engines]
    if missing:
        return f"no engine configured for {missing[0]}"
    if any(m.weights_bytes <= 0 for m in hub.models):
        return "a model has no readable weights"
    return None


def _insert_catalog(
    connection: duckdb.DuckDBPyConnection,
    catalog: GpuCatalog,
    models: list[ModelMetadata],
    engines: Mapping[str, str],
    prices: PriceResult,
) -> None:
    connection.executemany(
        "INSERT INTO gpus VALUES (?, ?, ?)",
        [(g.gpu_id, g.name, g.vram_gb) for g in catalog.gpus],
    )
    connection.executemany(
        "INSERT INTO models VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                m.model_id,
                m.model_id,
                m.license or "unknown",
                m.supports_tool_calling,
                engines[m.model_id],
                2
                * m.num_hidden_layers
                * m.num_key_value_heads
                * m.head_dim
                * KV_BYTES_PER_VALUE,
            )
            for m in models
        ],
    )
    connection.executemany(
        "INSERT INTO model_quantizations VALUES (?, ?, ?)",
        [
            (m.model_id, NATIVE_QUANTIZATION, m.weights_bytes / BYTES_PER_GB)
            for m in models
        ],
    )
    connection.executemany(
        "INSERT INTO price_list VALUES (?, ?, ?, ?, ?)",
        [
            (
                p.gpu_id,
                p.gpu_count,
                PRICE_PROVIDER,
                p.median_hourly_price,
                PRICE_CURRENCY,
            )
            for p in prices.prices
            if catalog.get(p.gpu_id) is not None
        ],
    )


def _activate(snapshot_file: Path, active_path: Path) -> None:
    """Swap the active file in one step so a reader sees the old or the new one."""
    active_path.parent.mkdir(parents=True, exist_ok=True)
    staged = active_path.with_name(active_path.name + ".new")
    shutil.copyfile(snapshot_file, staged)
    os.replace(staged, active_path)
