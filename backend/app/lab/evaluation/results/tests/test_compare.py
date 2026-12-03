"""P3.7: compare the stored records of two (model, quantization) on one dataset.

The service tests need TEST_LAB_DATABASE_URL.
"""

import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError
from app.db.lab import build_lab_sessionmaker
from app.lab.evaluation.results.compare import (
    Target,
    compare_records,
    compare_targets,
)
from app.lab.evaluation.results.records import MeasureRecord
from app.lab.evaluation.results.service import store_records
from conftest import BACKEND_DIR, run

NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
OWNER, OTHER = uuid.uuid4(), uuid.uuid4()
A1, A2 = "1" * 64, "2" * 64


def record(**changes: object) -> MeasureRecord:
    base: dict[str, object] = {
        "kpi_id": "top1_agreement",
        "value": 0.90,
        "unit": "ratio",
        "ci_low": None,
        "ci_high": None,
        "n": 128,
        "source": "compare",
        "config_hash": "a" * 64,
        "env_hash": "b" * 64,
        "catalog_hash": "c" * 64,
        "recorded_at": NOW,
        "model_id": "org/model",
        "quantization": "fp16",
        "dataset": "wikitext-2",
        "artifact_sha256": A1,
    }
    base.update(changes)
    return MeasureRecord(**base)  # type: ignore[arg-type]  # test helper


def test_a_kpi_on_both_sides_gives_the_value_of_each_and_the_difference() -> None:
    result = compare_records(
        [record(value=0.90)], [record(value=0.45, quantization="q4")]
    )
    [delta] = result.deltas
    assert (delta.kpi_id, delta.unit) == ("top1_agreement", "ratio")
    assert (delta.left, delta.right) == (0.90, 0.45)
    assert delta.difference == pytest.approx(-0.45)  # right minus left
    assert delta.relative == pytest.approx(-0.5)  # difference over left
    assert result.only_left == () and result.only_right == ()


def test_a_left_value_of_zero_has_no_relative_difference() -> None:
    [delta] = compare_records([record(value=0.0)], [record(value=0.2)]).deltas
    assert delta.relative is None
    assert delta.difference == pytest.approx(0.2)


def test_deltas_are_sorted_by_kpi_id() -> None:
    left = [record(kpi_id="zeta"), record(kpi_id="alpha")]
    right = [record(kpi_id="alpha"), record(kpi_id="zeta")]
    assert [d.kpi_id for d in compare_records(left, right).deltas] == ["alpha", "zeta"]


def test_a_kpi_on_one_side_only_is_listed_apart_and_not_compared() -> None:
    result = compare_records(
        [record(kpi_id="a_only"), record(kpi_id="both")],
        [record(kpi_id="both"), record(kpi_id="b_only")],
    )
    assert [d.kpi_id for d in result.deltas] == ["both"]
    assert result.only_left == ("a_only",)
    assert result.only_right == ("b_only",)


def test_with_several_records_of_a_kpi_the_latest_one_counts() -> None:
    old = record(value=0.1, recorded_at=NOW - timedelta(days=1))
    new = record(value=0.8, recorded_at=NOW)
    [delta] = compare_records([new, old], [record(value=0.8)]).deltas
    assert delta.left == 0.8


@pytest.mark.parametrize(
    ("left", "right", "overlap"),
    [
        ((0.8, 1.0), (0.5, 0.85), True),  # 0.85 lies inside 0.8..1.0
        ((0.8, 1.0), (0.5, 0.8), True),  # touching bounds overlap
        ((0.8, 1.0), (0.5, 0.79), False),
    ],
)
def test_the_intervals_overlap_or_not(
    left: tuple[float, float], right: tuple[float, float], overlap: bool
) -> None:
    a = record(value=0.9, ci_low=left[0], ci_high=left[1])
    b = record(value=0.6, ci_low=right[0], ci_high=right[1])
    [delta] = compare_records([a], [b]).deltas
    assert delta.intervals_overlap is overlap


def test_without_an_interval_on_both_sides_overlap_is_unknown() -> None:
    a = record(value=0.9, ci_low=0.8, ci_high=1.0)
    [delta] = compare_records([a], [record(value=0.6)]).deltas
    assert delta.intervals_overlap is None


def test_other_config_or_env_hashes_only_warn() -> None:
    other = record(config_hash="d" * 64, env_hash="e" * 64)
    [delta] = compare_records([record()], [other]).deltas
    assert delta.warnings == ("config_hash_differs", "env_hash_differs")
    [same] = compare_records([record()], [record()]).deltas
    assert same.warnings == ()


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"dataset": "c4"}, "dataset_mismatch"),
        ({"catalog_hash": "f" * 64}, "catalog_mismatch"),
        ({"unit": "percent"}, "unit_mismatch"),
    ],
)
def test_records_that_cannot_be_compared_raise(
    changes: dict[str, object], code: str
) -> None:
    with pytest.raises(DomainError) as error:
        compare_records([record()], [record(**changes)])
    assert error.value.code == code


def test_a_kpi_only_on_one_side_never_trips_the_catalog_check() -> None:
    other = record(kpi_id="other_kpi", catalog_hash="f" * 64)
    result = compare_records([record()], [other])
    assert result.deltas == ()


@pytest.mark.parametrize("side", ["left", "right"])
def test_a_side_without_records_raises(side: str) -> None:
    some = [record()]
    args = ([], some) if side == "left" else (some, [])
    with pytest.raises(DomainError) as error:
        compare_records(*args)
    assert error.value.code == "no_records"


# The service: reads only what the owner stored.


@pytest.fixture
def lab_url() -> str:
    url = os.environ.get("TEST_LAB_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_LAB_DATABASE_URL to a disposable PostgreSQL database")
    os.environ["LAB_DATABASE_URL"] = url
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini"), ini_section="lab"), "head")
    return url


def with_session(url: str, body: object) -> None:
    async def go() -> None:
        async with build_lab_sessionmaker(url)() as s:
            await s.execute(text("TRUNCATE result_files"))
            await s.commit()
            await body(s)  # type: ignore[operator]  # test helper

    run(go())


LEFT = Target("org/model", "fp16", A1)
RIGHT = Target("org/model", "q4", A2)


def test_compare_targets_reads_the_stored_records_of_the_owner(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        await store_records(
            s,
            OWNER,
            tmp_path,
            [
                record(value=0.9),
                record(value=0.5, quantization="q4", artifact_sha256=A2),
            ],
        )
        result = await compare_targets(s, OWNER, tmp_path, LEFT, RIGHT, "wikitext-2")
        [delta] = result.deltas
        assert (delta.left, delta.right) == (0.9, 0.5)

    with_session(lab_url, body)


def test_compare_targets_never_reads_another_owners_files(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        await store_records(
            s,
            OTHER,
            tmp_path,
            [record(), record(quantization="q4", artifact_sha256=A2)],
        )
        with pytest.raises(DomainError) as error:
            await compare_targets(s, OWNER, tmp_path, LEFT, RIGHT, "wikitext-2")
        assert error.value.code == "no_records"

    with_session(lab_url, body)


def test_compare_targets_ignores_records_of_another_dataset(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        await store_records(
            s,
            OWNER,
            tmp_path,
            [
                record(),
                record(quantization="q4", artifact_sha256=A2),
                record(dataset="c4", value=0.1),
            ],
        )
        result = await compare_targets(s, OWNER, tmp_path, LEFT, RIGHT, "wikitext-2")
        assert result.deltas[0].left == 0.9

    with_session(lab_url, body)


def test_two_artifacts_of_the_same_format_never_mix(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        await store_records(
            s,
            OWNER,
            tmp_path,
            [
                record(value=0.9),
                record(value=0.1, artifact_sha256=A2),  # same model, same format
                record(value=0.5, quantization="q4", artifact_sha256="3" * 64),
            ],
        )
        same_format = Target("org/model", "fp16", A2)
        other = Target("org/model", "q4", "3" * 64)
        [delta] = (
            await compare_targets(s, OWNER, tmp_path, same_format, other, "wikitext-2")
        ).deltas
        assert (delta.left, delta.right) == (0.1, 0.5)

    with_session(lab_url, body)


def test_records_without_an_artifact_hash_never_match_a_target(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        old = {"artifact_sha256": None}
        await store_records(
            s, OWNER, tmp_path, [record(**old), record(quantization="q4", **old)]
        )
        with pytest.raises(DomainError) as error:
            await compare_targets(s, OWNER, tmp_path, LEFT, RIGHT, "wikitext-2")
        assert error.value.code == "no_records"

    with_session(lab_url, body)


def test_a_different_sample_size_warns_limit_mismatch() -> None:
    [delta] = compare_records([record(n=100)], [record(n=50)]).deltas
    assert "limit_mismatch" in delta.warnings
    [same] = compare_records([record(n=100)], [record(n=100)]).deltas
    assert "limit_mismatch" not in same.warnings


@pytest.mark.parametrize("revision", [None, "unpinned"])
def test_an_unpinned_lm_eval_dataset_warns_dataset_unpinned(
    revision: str | None,
) -> None:
    unpinned = record(source="lm-eval", dataset_revision=revision)
    pinned = record(source="lm-eval", dataset_revision="abc123")
    [bad] = compare_records([unpinned], [pinned]).deltas
    assert "dataset_unpinned" in bad.warnings
    [good] = compare_records([pinned], [pinned]).deltas
    assert "dataset_unpinned" not in good.warnings


def test_a_non_lm_eval_record_does_not_warn_dataset_unpinned() -> None:
    [delta] = compare_records([record()], [record()]).deltas
    assert "dataset_unpinned" not in delta.warnings
