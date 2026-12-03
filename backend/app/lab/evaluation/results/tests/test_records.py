"""P3.6: a result is a measure record; a file of records is Parquet written by DuckDB.

Hand-checked values: the file round-trips exactly, a bad record is refused before any
file exists, and the query filters by kpi, model, quantization and dataset.
"""

from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import duckdb
import pytest

from app.core.errors import DomainError
from app.lab.evaluation.results.parquet import (
    query_records,
    read_records,
    write_records,
)
from app.lab.evaluation.results.records import MeasureRecord

H1, H2, H3 = "a" * 64, "b" * 64, "c" * 64
NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)


def record(**changes: object) -> MeasureRecord:
    base: dict[str, object] = {
        "kpi_id": "kl_divergence_mean",
        "value": 0.25,
        "unit": "nats",
        "ci_low": 0.2,
        "ci_high": 0.3,
        "n": 128,
        "source": "compare",
        "config_hash": H1,
        "env_hash": H2,
        "catalog_hash": H3,
        "recorded_at": NOW,
        "model_id": "org/model",
        "quantization": "fp8",
        "dataset": "wikitext-2",
        "artifact_sha256": None,
        "dataset_revision": None,
    }
    base.update(changes)
    return MeasureRecord(**base)  # type: ignore[arg-type]  # test helper


def test_a_record_without_interval_is_valid() -> None:
    made = record(ci_low=None, ci_high=None)
    assert made.ci_low is None and made.ci_high is None


@pytest.mark.parametrize(
    "changes",
    [
        {"kpi_id": ""},
        {"kpi_id": "Has Space"},
        {"value": float("nan")},
        {"value": float("inf")},
        {"n": -1},
        {"ci_low": 0.2, "ci_high": None},
        {"ci_low": None, "ci_high": 0.3},
        {"ci_low": 0.4, "ci_high": 0.3},
        {"ci_low": 0.26, "ci_high": 0.3},  # the value 0.25 is below the interval
        {"config_hash": "xyz"},
        {"env_hash": "A" * 64},  # upper case is not our hash form
        {"catalog_hash": "a" * 63},
        {"recorded_at": datetime(2026, 12, 3, 10, 0)},  # naive
        {"unit": ""},
        {"model_id": ""},
        {"quantization": ""},
        {"dataset": ""},
    ],
)
def test_a_bad_record_is_refused(changes: dict[str, object]) -> None:
    with pytest.raises(DomainError) as error:
        record(**changes)
    assert error.value.code == "record_invalid"


def test_the_time_is_kept_in_utc() -> None:
    plus_two = timezone(timedelta(hours=2))
    made = record(recorded_at=datetime(2026, 12, 3, 12, 0, tzinfo=plus_two))
    assert made.recorded_at == NOW
    assert made.recorded_at.utcoffset() == timedelta(0)


def test_write_then_read_gives_the_same_records(tmp_path: Path) -> None:
    records = [
        record(),
        record(kpi_id="top1_agreement", value=0.98, ci_low=None, ci_high=None),
    ]
    digest = write_records(tmp_path / "r.parquet", records)
    assert read_records(tmp_path / "r.parquet") == records
    assert digest.size_bytes == (tmp_path / "r.parquet").stat().st_size
    assert len(digest.sha256) == 64


def test_write_given_no_records_raises_and_leaves_no_file(tmp_path: Path) -> None:
    with pytest.raises(DomainError) as error:
        write_records(tmp_path / "r.parquet", [])
    assert error.value.code == "records_empty"
    assert list(tmp_path.iterdir()) == []


def test_write_over_an_existing_file_is_refused_and_keeps_it(tmp_path: Path) -> None:
    path = tmp_path / "r.parquet"
    write_records(path, [record()])
    before = path.read_bytes()
    with pytest.raises(DomainError) as error:
        write_records(path, [record(value=0.5, ci_low=None, ci_high=None)])
    assert error.value.code == "records_exist"
    assert path.read_bytes() == before


def test_write_leaves_no_partial_file(tmp_path: Path) -> None:
    write_records(tmp_path / "r.parquet", [record()])
    assert [p.name for p in tmp_path.iterdir()] == ["r.parquet"]


def test_a_text_with_a_quote_survives_the_round_trip(tmp_path: Path) -> None:
    odd = record(source="it's a 'quote'; drop table x", dataset="d'ataset")
    write_records(tmp_path / "r.parquet", [odd])
    assert read_records(tmp_path / "r.parquet") == [odd]


def test_read_given_another_file_raises(tmp_path: Path) -> None:
    (tmp_path / "x.parquet").write_text("not parquet")
    with pytest.raises(DomainError) as error:
        read_records(tmp_path / "x.parquet")
    assert error.value.code == "records_unreadable"


def test_read_given_a_parquet_of_another_shape_raises(tmp_path: Path) -> None:
    import duckdb

    path = tmp_path / "other.parquet"
    with duckdb.connect() as con:
        con.execute(f"copy (select 1 as a) to '{path.as_posix()}' (format parquet)")
    with pytest.raises(DomainError) as error:
        read_records(path)
    assert error.value.code == "records_unreadable"


@pytest.fixture
def two_files(tmp_path: Path) -> list[Path]:
    first, second = tmp_path / "a.parquet", tmp_path / "b.parquet"
    write_records(
        first,
        [
            record(),
            record(kpi_id="top1_agreement", value=0.98, ci_low=None, ci_high=None),
        ],
    )
    write_records(
        second,
        [
            record(quantization="awq", value=0.4, ci_low=None, ci_high=None),
            record(dataset="hellaswag", value=0.3, ci_low=None, ci_high=None),
        ],
    )
    return [first, second]


def test_query_without_filters_returns_every_record_of_every_file(
    two_files: list[Path],
) -> None:
    assert len(query_records(two_files)) == 4


def test_query_filters_by_kpi_model_quantization_and_dataset(
    two_files: list[Path],
) -> None:
    assert [r.value for r in query_records(two_files, kpi_id="top1_agreement")] == [
        0.98
    ]
    assert [r.quantization for r in query_records(two_files, quantization="awq")] == [
        "awq"
    ]
    assert [r.dataset for r in query_records(two_files, dataset="hellaswag")] == [
        "hellaswag"
    ]
    assert len(query_records(two_files, model_id="org/model")) == 4
    assert query_records(two_files, model_id="other/model") == []


def test_query_combines_filters(two_files: list[Path]) -> None:
    found = query_records(two_files, kpi_id="kl_divergence_mean", quantization="fp8")
    assert [(r.quantization, r.dataset) for r in found] == [
        ("fp8", "wikitext-2"),
        ("fp8", "hellaswag"),
    ]


def test_query_treats_a_filter_as_data_not_sql(two_files: list[Path]) -> None:
    assert query_records(two_files, kpi_id="x' or '1'='1") == []


def test_query_given_no_files_is_empty() -> None:
    assert query_records([]) == []


def test_query_given_an_unreadable_file_raises(
    two_files: list[Path], tmp_path: Path
) -> None:
    bad = tmp_path / "bad.parquet"
    bad.write_text("nope")
    with pytest.raises(DomainError) as error:
        query_records([*two_files, bad])
    assert error.value.code == "records_unreadable"


def test_artifact_hash_and_dataset_revision_round_trip_and_filter(
    tmp_path: Path,
) -> None:
    path = tmp_path / "a.parquet"
    write_records(
        path,
        [record(artifact_sha256=H1, dataset_revision="r1"), record(artifact_sha256=H2)],
    )
    [first, second] = read_records(path)
    assert (first.artifact_sha256, first.dataset_revision) == (H1, "r1")
    assert (second.artifact_sha256, second.dataset_revision) == (H2, None)
    assert query_records([path], artifact_sha256=H2) == [second]


def test_a_bad_artifact_hash_is_refused() -> None:
    with pytest.raises(DomainError) as error:
        record(artifact_sha256="xyz")
    assert error.value.code == "record_invalid"


def test_a_file_written_before_the_artifact_column_reads_as_null(
    tmp_path: Path,
) -> None:
    path = tmp_path / "old.parquet"
    con = duckdb.connect()
    con.execute(
        "create table t as select 'acc' kpi_id, 0.5::DOUBLE value, 'fraction' unit,"
        " NULL::DOUBLE ci_low, NULL::DOUBLE ci_high, 10::BIGINT n, 'lm-eval' source,"
        f" '{H1}' config_hash, '{H2}' env_hash, '{H3}' catalog_hash,"
        " TIMESTAMPTZ '2026-12-03 10:00:00+00' recorded_at, 'm' model_id,"
        " 'fp8' quantization, 'hellaswag' dataset"
    )
    con.execute(f"copy t to '{path.as_posix()}' (format parquet)")
    con.close()
    [old] = read_records(path)
    assert old.artifact_sha256 is None and old.dataset_revision is None
    assert query_records([path], artifact_sha256=H1) == []
