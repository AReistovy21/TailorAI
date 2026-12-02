"""P3.6: the Lab database keeps only the file of records.

Needs TEST_LAB_DATABASE_URL.
"""

import asyncio
import os
import re
import uuid
from collections.abc import Callable, Coroutine
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError
from app.db.lab import build_lab_sessionmaker
from app.lab.evaluation.results import parquet
from app.lab.evaluation.results.models import ResultFile
from app.lab.evaluation.results.records import MeasureRecord
from app.lab.evaluation.results.service import (
    list_result_files,
    query_for_owner,
    store_records,
)
from conftest import BACKEND_DIR, run

A, B = uuid.uuid4(), uuid.uuid4()
NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)


def record(**changes: object) -> MeasureRecord:
    base: dict[str, object] = {
        "kpi_id": "kl_divergence_mean",
        "value": 0.25,
        "unit": "nats",
        "ci_low": None,
        "ci_high": None,
        "n": 128,
        "source": "compare",
        "config_hash": "a" * 64,
        "env_hash": "b" * 64,
        "catalog_hash": "c" * 64,
        "recorded_at": NOW,
        "model_id": "org/model",
        "quantization": "fp8",
        "dataset": "wikitext-2",
    }
    base.update(changes)
    return MeasureRecord(**base)  # type: ignore[arg-type]  # test helper


@pytest.fixture
def lab_url() -> str:
    url = os.environ.get("TEST_LAB_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_LAB_DATABASE_URL to a disposable PostgreSQL database")
    os.environ["LAB_DATABASE_URL"] = url
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini"), ini_section="lab"), "head")
    return url


def in_clean_session(
    url: str, body: Callable[[AsyncSession], Coroutine[object, object, None]]
) -> None:
    async def go() -> None:
        async with build_lab_sessionmaker(url)() as s:
            await s.execute(text("TRUNCATE result_files"))
            await s.commit()
            await body(s)

    run(go())


async def count(s: AsyncSession) -> int:
    return await s.scalar(select(func.count()).select_from(ResultFile)) or 0


def files_under(root: Path) -> list[Path]:
    return [p for p in root.rglob("*") if p.is_file()]


# The model


def make(**kw: object) -> ResultFile:
    base: dict[str, object] = {
        "owner_id": A,
        "path": "results/x.parquet",
        "size_bytes": 10,
        "sha256": "d" * 64,
        "n_records": 1,
    }
    return ResultFile(**{**base, **kw})


def test_result_file_given_same_owner_and_sha_twice_is_rejected(lab_url: str) -> None:
    async def body(s: AsyncSession) -> None:
        s.add(make())
        await s.commit()
        s.add(make(path="results/y.parquet"))
        with pytest.raises(IntegrityError):
            await s.commit()

    in_clean_session(lab_url, body)


def test_result_file_given_negative_size_is_rejected(lab_url: str) -> None:
    async def body(s: AsyncSession) -> None:
        s.add(make(size_bytes=-1))
        with pytest.raises(IntegrityError):
            await s.commit()

    in_clean_session(lab_url, body)


def test_migration_0006_given_downgrade_then_upgrade_restores_the_table(
    lab_url: str,
) -> None:
    config = Config(str(BACKEND_DIR / "alembic.ini"), ini_section="lab")

    async def tables() -> set[str]:
        async with build_lab_sessionmaker(lab_url)() as s:
            rows = await s.execute(
                text("select table_name from information_schema.tables")
            )
            return {r[0] for r in rows}

    command.downgrade(config, "0005")
    assert "result_files" not in run(tables())
    command.upgrade(config, "head")
    assert "result_files" in run(tables())


# The service


def test_store_writes_one_file_under_the_data_dir_and_registers_it(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        stored = await store_records(s, A, tmp_path, [record(), record(value=0.5)])
        assert stored.owner_id == A and stored.n_records == 2
        assert re.fullmatch(rf"results/{A}/[0-9a-f-]{{36}}\.parquet", stored.path)
        on_disk = tmp_path / stored.path
        assert stored.size_bytes == on_disk.stat().st_size
        assert files_under(tmp_path) == [on_disk]
        assert await count(s) == 1

    in_clean_session(lab_url, body)


def test_store_never_puts_input_text_in_the_path(lab_url: str, tmp_path: Path) -> None:
    async def body(s: AsyncSession) -> None:
        odd = record(model_id="../../evil", dataset="..\\x", quantization="/etc")
        stored = await store_records(s, A, tmp_path, [odd])
        assert "evil" not in stored.path and ".." not in stored.path
        assert (tmp_path / stored.path).resolve().is_relative_to(tmp_path.resolve())

    in_clean_session(lab_url, body)


def test_store_given_the_same_records_twice_keeps_one_row_and_one_file(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        first = await store_records(s, A, tmp_path, [record()])
        second = await store_records(s, A, tmp_path, [record()])
        assert second.id == first.id
        assert await count(s) == 1
        assert files_under(tmp_path) == [tmp_path / first.path]

    in_clean_session(lab_url, body)


def test_store_given_no_records_leaves_no_row_and_no_file(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        with pytest.raises(DomainError) as error:
            await store_records(s, A, tmp_path, [])
        assert error.value.code == "records_empty"
        assert await count(s) == 0
        assert files_under(tmp_path) == []

    in_clean_session(lab_url, body)


def test_store_given_a_failed_write_leaves_no_row_and_no_file(
    lab_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_copy(path: Path, records: object) -> None:
        path.write_bytes(b"half a file")
        raise OSError("disk full")

    monkeypatch.setattr(parquet, "_copy_to", broken_copy)

    async def body(s: AsyncSession) -> None:
        with pytest.raises(OSError):
            await store_records(s, A, tmp_path, [record()])
        assert await count(s) == 0
        assert files_under(tmp_path) == []

    in_clean_session(lab_url, body)


def test_store_given_a_failed_commit_leaves_no_file(
    lab_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def body(s: AsyncSession) -> None:
        async def broken_commit() -> None:
            raise OSError("database gone")

        monkeypatch.setattr(s, "commit", broken_commit)
        with pytest.raises(OSError):
            await store_records(s, A, tmp_path, [record()])
        assert files_under(tmp_path) == []

    in_clean_session(lab_url, body)
    run(_assert_empty(lab_url))


async def _assert_empty(url: str) -> None:
    async with build_lab_sessionmaker(url)() as s:
        assert await count(s) == 0


def test_list_gives_only_the_owners_files_newest_first(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        old = await store_records(s, A, tmp_path, [record(value=0.1)])
        new = await store_records(s, A, tmp_path, [record(value=0.2)])
        await store_records(s, B, tmp_path, [record(value=0.3)])
        rows, total = await list_result_files(s, A, limit=10, offset=0)
        assert total == 2
        assert {r.id for r in rows} == {old.id, new.id}
        page, total = await list_result_files(s, A, limit=1, offset=1)
        assert total == 2 and len(page) == 1
        assert await list_result_files(s, uuid.uuid4(), limit=10, offset=0) == ([], 0)

    in_clean_session(lab_url, body)


def test_query_for_owner_reads_only_that_owners_files(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        await store_records(s, A, tmp_path, [record(), record(quantization="awq")])
        await store_records(s, B, tmp_path, [record(dataset="hellaswag")])
        mine = await query_for_owner(s, A, tmp_path)
        assert sorted(r.quantization for r in mine) == ["awq", "fp8"]
        assert [r.dataset for r in await query_for_owner(s, B, tmp_path)] == [
            "hellaswag"
        ]
        assert await query_for_owner(s, A, tmp_path, dataset="hellaswag") == []
        assert [
            r.quantization
            for r in await query_for_owner(s, A, tmp_path, quantization="awq")
        ] == ["awq"]
        assert await query_for_owner(s, uuid.uuid4(), tmp_path) == []

    in_clean_session(lab_url, body)


def test_the_same_records_of_two_owners_are_two_rows(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        mine = await store_records(s, A, tmp_path, [record()])
        theirs = await store_records(s, B, tmp_path, [record()])
        assert mine.id != theirs.id and mine.path != theirs.path
        assert await count(s) == 2

    in_clean_session(lab_url, body)


def test_query_given_a_tampered_file_raises_corrupt(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        stored = await store_records(s, A, tmp_path, [record()])
        other = tmp_path / "other.parquet"
        parquet.write_records(other, [record(value=0.9)])
        os.replace(
            other, tmp_path / stored.path
        )  # a valid file, not the registered one
        with pytest.raises(DomainError) as error:
            await query_for_owner(s, A, tmp_path)
        assert error.value.code == "result_file_corrupt"

    in_clean_session(lab_url, body)


def test_query_given_a_vanished_file_raises_corrupt(
    lab_url: str, tmp_path: Path
) -> None:
    async def body(s: AsyncSession) -> None:
        stored = await store_records(s, A, tmp_path, [record()])
        (tmp_path / stored.path).unlink()
        with pytest.raises(DomainError) as error:
            await query_for_owner(s, A, tmp_path)
        assert error.value.code == "result_file_corrupt"

    in_clean_session(lab_url, body)


def test_two_sessions_storing_the_same_records_keep_one_row_and_one_file(
    lab_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    both_looked = asyncio.Event()
    looked = 0

    def wait_after_first_lookup(s: AsyncSession) -> None:
        real = s.scalar
        calls = 0

        async def scalar(*args: Any, **kwargs: Any) -> Any:
            nonlocal calls, looked
            result = await real(*args, **kwargs)
            calls += 1
            if calls == 1:  # the lookup of an existing file
                looked += 1
                if looked == 2:
                    both_looked.set()
                await both_looked.wait()
            return result

        monkeypatch.setattr(s, "scalar", scalar)

    async def go() -> None:
        maker = build_lab_sessionmaker(lab_url)
        async with maker() as s:
            await s.execute(text("TRUNCATE result_files"))
            await s.commit()
        async with maker() as a, maker() as b:
            wait_after_first_lookup(a)
            wait_after_first_lookup(b)
            first, second = await asyncio.gather(
                store_records(a, A, tmp_path, [record()]),
                store_records(b, A, tmp_path, [record()]),
            )
        assert first.id == second.id
        async with maker() as s:
            assert await count(s) == 1
        assert files_under(tmp_path) == [tmp_path / first.path]

    run(go())
