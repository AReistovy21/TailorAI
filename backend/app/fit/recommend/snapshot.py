"""Adapter over the Fit Snapshot Store: one immutable DuckDB file, opened read-only."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import duckdb


@dataclass(frozen=True)
class ModelVariant:
    """A catalog model in one quantization."""

    model_id: str
    model_name: str
    license: str
    has_tool_calling: bool
    engine: str
    kv_cache_bytes_per_token: int
    quantization: str
    weights_gb: float


@dataclass(frozen=True)
class GpuOffer:
    """A GPU sold in a given count by the fixed price list."""

    gpu_id: str
    gpu_name: str
    vram_gb: float
    gpu_count: int


@dataclass(frozen=True)
class Snapshot:
    """The catalog data of one snapshot and the SHA-256 of its file."""

    variants: list[ModelVariant]
    offers: list[GpuOffer]
    snapshot_hash: str


VARIANTS_SQL = """
    SELECT m.model_id, m.name, m.license, m.tool_calling, m.engine,
           m.kv_cache_bytes_per_token, q.quantization, q.weights_gb
    FROM models m JOIN model_quantizations q USING (model_id)
"""
OFFERS_SQL = """
    SELECT DISTINCT g.gpu_id, g.name, g.vram_gb, p.gpu_count
    FROM gpus g JOIN price_list p USING (gpu_id)
"""


class DuckDbSnapshotStore:
    """Reads models, GPUs and the fixed price list of the snapshot file."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> Snapshot:
        """Read the catalog and hash the file; never writes, never uses the network."""
        # shortcut: hashes the whole file on every call; cache by file if snapshots
        # grow large enough for it to show in request time.
        with self._path.open("rb") as file:
            snapshot_hash = hashlib.file_digest(file, "sha256").hexdigest()
        with duckdb.connect(str(self._path), read_only=True) as connection:
            variants = [
                ModelVariant(*row)
                for row in connection.execute(VARIANTS_SQL).fetchall()
            ]
            offers = [
                GpuOffer(*row) for row in connection.execute(OFFERS_SQL).fetchall()
            ]
        return Snapshot(variants=variants, offers=offers, snapshot_hash=snapshot_hash)
