"""A file of measure records: Parquet written and queried through DuckDB."""

import os
from collections.abc import Sequence
from dataclasses import astuple, fields
from pathlib import Path

import duckdb

from app.core.errors import DomainError
from app.lab.artifacts.hashing import ArtifactDigest, hash_artifact
from app.lab.evaluation.results.records import MeasureRecord

_COLUMNS: tuple[tuple[str, str], ...] = (
    ("kpi_id", "VARCHAR"),
    ("value", "DOUBLE"),
    ("unit", "VARCHAR"),
    ("ci_low", "DOUBLE"),
    ("ci_high", "DOUBLE"),
    ("n", "BIGINT"),
    ("source", "VARCHAR"),
    ("config_hash", "VARCHAR"),
    ("env_hash", "VARCHAR"),
    ("catalog_hash", "VARCHAR"),
    ("recorded_at", "TIMESTAMP WITH TIME ZONE"),
    ("model_id", "VARCHAR"),
    ("quantization", "VARCHAR"),
    ("dataset", "VARCHAR"),
    ("artifact_sha256", "VARCHAR"),
    ("dataset_revision", "VARCHAR"),
)
_OPTIONAL = ("artifact_sha256", "dataset_revision")  # files on disk may lack them
assert [c for c, _ in _COLUMNS] == [f.name for f in fields(MeasureRecord)]
_NAMES = ", ".join(c for c, _ in _COLUMNS)
_FILTERS = ("kpi_id", "model_id", "quantization", "dataset", "artifact_sha256")


def _connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("set TimeZone = 'UTC'")  # timestamps come back in UTC
    return con


def _copy_to(path: Path, records: Sequence[MeasureRecord]) -> None:
    schema = ", ".join(f"{c} {t}" for c, t in _COLUMNS)
    marks = ", ".join("?" for _ in _COLUMNS)
    target = "'" + path.as_posix().replace("'", "''") + "'"  # COPY takes no parameter
    with _connect() as con:
        con.execute(f"create table records ({schema})")
        con.executemany(f"insert into records values ({marks})", map(astuple, records))
        con.execute(f"copy records to {target} (format parquet)")


def write_records(path: Path, records: Sequence[MeasureRecord]) -> ArtifactDigest:
    """Write `records` to a new file at `path`, through a `.partial` file."""
    if not records:
        raise DomainError("records_empty", "There are no records to write.")
    if path.exists():
        raise DomainError("records_exist", "A file of records is already there.")
    partial = path.with_name(path.name + ".partial")
    try:
        _copy_to(partial, records)
        os.replace(partial, path)
    finally:
        partial.unlink(missing_ok=True)
    return hash_artifact(path)


def _unreadable() -> DomainError:
    return DomainError("records_unreadable", "The file is not a readable record file.")


def _select(files: list[str], where: str, params: list[object]) -> list[MeasureRecord]:
    scan = "read_parquet(?, filename = true, file_row_number = true)"
    with _connect() as con:
        shape = con.execute(f"describe select * from {scan}", [files]).fetchall()
        have = {r[0]: r[1] for r in shape}
        # a column the old files lack reads as null, so it never matches a hash
        project = ", ".join(
            c if c in have else f"NULL::VARCHAR as {c}" for c, _ in _COLUMNS
        )
        if any(have.get(c, t) != t for c, t in _COLUMNS) or any(
            c not in have for c, _ in _COLUMNS if c not in _OPTIONAL
        ):
            raise _unreadable()
        rows = con.execute(
            f"select {_NAMES} from (select {project}, filename, file_row_number"
            f" from {scan}) {where}"
            " order by list_position(?, filename), file_row_number",
            [files, *params, files],
        ).fetchall()
    return [MeasureRecord(*row) for row in rows]


def query_records(
    paths: Sequence[Path],
    *,
    kpi_id: str | None = None,
    model_id: str | None = None,
    quantization: str | None = None,
    dataset: str | None = None,
    artifact_sha256: str | None = None,
) -> list[MeasureRecord]:
    """The records of `paths` that match every given filter, in file then row order."""
    if not paths:
        return []
    given = dict(
        zip(
            _FILTERS,
            (kpi_id, model_id, quantization, dataset, artifact_sha256),
            strict=True,
        )
    )
    used = {c: v for c, v in given.items() if v is not None}
    # Only fixed column names reach the text; every value is a bound parameter.
    where = ("where " + " and ".join(f"{c} = ?" for c in used)) if used else ""
    try:
        return _select([p.as_posix() for p in paths], where, list(used.values()))
    except (duckdb.Error, DomainError) as exc:
        raise _unreadable() from exc


def read_records(path: Path) -> list[MeasureRecord]:
    """Read a file from `write_records`; any other file is `records_unreadable`."""
    return query_records([path])
