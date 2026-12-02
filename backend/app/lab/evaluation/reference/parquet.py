"""Reference file: one Parquet row per position, written and read through DuckDB."""

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

import duckdb
import numpy as np
import numpy.typing as npt

from app.core.errors import DomainError
from app.lab.artifacts.hashing import ArtifactDigest, hash_artifact

_META_KEY = "tailorai.reference"


@dataclass(frozen=True)
class ReferenceMeta:
    """What the reference was computed from; kept in the Parquet key-value metadata."""

    model_id: str
    dataset_hash: str
    tokenizer_hash: str
    k: int
    window: int
    dtype: str | None = None  # None: a reference written before it was recorded


@dataclass(frozen=True)
class Reference:
    """Top-k ids and probabilities (n, k) and residual mass (n,) of each position."""

    meta: ReferenceMeta
    ids: npt.NDArray[np.int32]
    probs: npt.NDArray[np.float64]
    residual: npt.NDArray[np.float64]


def _sql_text(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _check_shapes(ref: Reference) -> None:
    n = ref.ids.shape[0] if ref.ids.ndim == 2 else -1
    if n < 0 or ref.probs.shape != ref.ids.shape or ref.residual.shape != (n,):
        raise DomainError(
            "reference_invalid",
            "The reference ids, probabilities and residual differ in shape.",
        )


def _copy_to(path: Path, ref: Reference) -> None:
    meta = _sql_text(json.dumps(asdict(ref.meta)))
    with duckdb.connect() as con:
        con.execute(
            "create table ref as select unnest(?::integer[][]) as token_ids,"
            " unnest(?::double[][]) as probs, unnest(?::double[]) as residual",
            [ref.ids.tolist(), ref.probs.tolist(), ref.residual.tolist()],
        )
        con.execute(
            f"copy ref to {_sql_text(path.as_posix())}"
            f" (format parquet, kv_metadata {{{_sql_text(_META_KEY)}: {meta}}})"
        )


def write_reference(path: Path, ref: Reference) -> ArtifactDigest:
    """Write `ref` to `path` through a `.partial` file, so a failure leaves nothing."""
    _check_shapes(ref)
    partial = path.with_name(path.name + ".partial")
    try:
        _copy_to(partial, ref)
        os.replace(partial, path)
    finally:
        partial.unlink(missing_ok=True)
    return hash_artifact(path)


def _unreadable() -> DomainError:
    return DomainError("reference_unreadable", "The file is not a readable reference.")


def _read_meta(con: duckdb.DuckDBPyConnection, file: str) -> ReferenceMeta:
    row = con.execute(
        "select value from parquet_kv_metadata(?) where decode(key) = ?",
        [file, _META_KEY],
    ).fetchone()
    if row is None:
        raise _unreadable()
    fields = json.loads(bytes(row[0]))
    return ReferenceMeta(**fields)


def read_reference(path: Path) -> Reference:
    """Read a file from `write_reference`; any other file is `reference_unreadable`."""
    file = path.as_posix()
    try:
        with duckdb.connect() as con:
            meta = _read_meta(con, file)
            rows = con.execute(
                "select token_ids, probs, residual from read_parquet(?)", [file]
            ).fetchall()
    except (duckdb.Error, ValueError, TypeError) as exc:
        raise _unreadable() from exc
    return Reference(
        meta=meta,
        ids=np.array([r[0] for r in rows], dtype=np.int32),
        probs=np.array([r[1] for r in rows], dtype=np.float64),
        residual=np.array([r[2] for r in rows], dtype=np.float64),
    )
