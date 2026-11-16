"""DuckDB snapshot adapter: reads the catalog read-only and hashes the file."""

import hashlib
from pathlib import Path

import pytest

from app.fit.recommend.snapshot import DuckDbSnapshotStore, GpuOffer, ModelVariant
from app.fit.recommend.tests.snapshot_factory import write_snapshot


@pytest.fixture
def snapshot_path(tmp_path: Path) -> Path:
    return write_snapshot(tmp_path / "snapshot.duckdb")


def test_load_given_snapshot_file_returns_variants_and_distinct_gpu_offers(
    snapshot_path: Path,
) -> None:
    snapshot = DuckDbSnapshotStore(snapshot_path).load()

    assert (
        ModelVariant(
            "m-small", "Small 8B", "apache-2.0", True, "vllm", 131072, "int4", 4.0
        )
        in snapshot.variants
    )
    assert len(snapshot.variants) == 4
    # Two providers sell 1x L4: the offer appears once.
    assert sorted(snapshot.offers, key=lambda o: o.gpu_count) == [
        GpuOffer("l4", "NVIDIA L4", 24.0, 1),
        GpuOffer("l4", "NVIDIA L4", 24.0, 2),
    ]


def test_load_returns_sha256_of_the_file_and_leaves_it_unchanged(
    snapshot_path: Path,
) -> None:
    before = snapshot_path.read_bytes()

    snapshot = DuckDbSnapshotStore(snapshot_path).load()

    assert snapshot.snapshot_hash == hashlib.sha256(before).hexdigest()
    assert snapshot_path.read_bytes() == before
