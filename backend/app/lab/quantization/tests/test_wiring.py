"""Wiring: stale staging folders removed at start, unexpected job errors logged."""

import logging
import uuid
from pathlib import Path
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.jobs.runner import JobContext, JobFailure
from app.core.settings import Settings
from app.lab.quantization.registry import PluginRegistry
from app.lab.quantization.wiring import (
    build_quantizers,
    quantization_handler,
    remove_stale_partials,
)
from app.lab.recipes.schema import Recipe


def test_remove_stale_partials_removes_only_partial_folders(tmp_path: Path) -> None:
    work = tmp_path / "artifacts"
    (work / "m.abc.fp8.1234abcd.partial").mkdir(parents=True)
    (work / "m.abc.fp8.1234abcd.partial" / "model.safetensors").write_bytes(b"x")
    (work / "m.abc.fp8").mkdir()
    (work / "notes.partial").write_text("a file, not a folder")
    (work / "model.gguf").write_bytes(b"x")
    remove_stale_partials(work)
    assert sorted(p.name for p in work.iterdir()) == [
        "m.abc.fp8",
        "model.gguf",
        "notes.partial",
    ]


def test_remove_stale_partials_given_no_work_dir_does_nothing(tmp_path: Path) -> None:
    remove_stale_partials(tmp_path / "missing")
    assert list(tmp_path.iterdir()) == []


def test_build_quantizers_removes_stale_partials_once(tmp_path: Path) -> None:
    stale = tmp_path / "artifacts" / "m.abc.fp8.1234abcd.partial"
    stale.mkdir(parents=True)
    settings = Settings(
        core_database_url="unused",
        redis_url="unused",
        allowed_origin="http://localhost",
        lab_data_dir=tmp_path,
    )
    build_quantizers(settings)
    assert not stale.exists()


def test_handler_given_an_unexpected_error_logs_it_and_hides_it_from_the_job(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def broken_maker() -> AsyncSession:
        raise RuntimeError("database down at /secret/host/path")

    handler = quantization_handler(
        cast(async_sessionmaker[AsyncSession], broken_maker),
        PluginRegistry(),
        Path("unused"),
        uuid.uuid4(),
        Recipe(source_model="org/m", method="fp8", format="fp8"),
    )
    with caplog.at_level(logging.ERROR), pytest.raises(JobFailure) as failure:
        handler(cast(JobContext, object()))
    assert "Traceback" in caplog.text and "/secret/host/path" in caplog.text
    assert failure.value.code == "quantization_failed"
    assert "secret" not in failure.value.message
