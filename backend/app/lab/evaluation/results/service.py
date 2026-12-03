"""Store and query the result records of one owner."""

import asyncio
import uuid
from collections.abc import Sequence
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError
from app.lab.artifacts.hashing import hash_artifact
from app.lab.evaluation.results.models import ResultFile
from app.lab.evaluation.results.parquet import query_records, write_records
from app.lab.evaluation.results.records import MeasureRecord


async def _find(
    session: AsyncSession, owner_id: uuid.UUID, sha256: str
) -> ResultFile | None:
    return await session.scalar(
        select(ResultFile).where(
            ResultFile.owner_id == owner_id, ResultFile.sha256 == sha256
        )
    )


async def _register(session: AsyncSession, row: ResultFile) -> tuple[ResultFile, bool]:
    """The row now in the database, and whether it is the one just added."""
    existing = await _find(session, row.owner_id, row.sha256)
    if existing is not None:
        return existing, False
    session.add(row)
    try:
        await session.commit()
        return row, True
    except IntegrityError:  # another session registered the same bytes meanwhile
        await session.rollback()
        existing = await _find(session, row.owner_id, row.sha256)
        if existing is None:
            raise
        return existing, False


async def store_records(
    session: AsyncSession,
    owner_id: uuid.UUID,
    data_dir: Path,
    records: Sequence[MeasureRecord],
) -> ResultFile:
    """Write `records` to a new file of the owner and register it.

    The same bytes already registered for the owner give back that row.
    """
    # A generated name only: nothing from the records reaches the path.
    rel = f"results/{owner_id}/{uuid.uuid4()}.parquet"
    path = data_dir / rel
    if records:
        path.parent.mkdir(parents=True, exist_ok=True)
    digest = await asyncio.to_thread(write_records, path, records)
    row = ResultFile(
        owner_id=owner_id,
        path=rel,
        size_bytes=digest.size_bytes,
        sha256=digest.sha256,
        n_records=len(records),
    )
    try:
        stored, is_new = await _register(session, row)
    except BaseException:
        path.unlink(missing_ok=True)  # no row points to it
        raise
    if not is_new:
        path.unlink(missing_ok=True)  # a duplicate copy nobody points to
    return stored


async def list_result_files(
    session: AsyncSession, owner_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[ResultFile], int]:
    """The owner's result files, newest first, and how many there are in all."""
    total = await session.scalar(
        select(func.count())
        .select_from(ResultFile)
        .where(ResultFile.owner_id == owner_id)
    )
    rows = await session.scalars(
        select(ResultFile)
        .where(ResultFile.owner_id == owner_id)
        .order_by(ResultFile.created_at.desc(), ResultFile.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


def _checked(data_dir: Path, row: ResultFile) -> Path:
    """The file of `row`, if it is still the one registered."""
    path = data_dir / row.path
    try:
        intact = hash_artifact(path).sha256 == row.sha256
    except (DomainError, OSError):
        intact = False
    if not intact:
        raise DomainError(
            "result_file_corrupt", "A result file is missing or was changed on disk."
        )
    return path


async def query_for_owner(
    session: AsyncSession,
    owner_id: uuid.UUID,
    data_dir: Path,
    *,
    kpi_id: str | None = None,
    model_id: str | None = None,
    quantization: str | None = None,
    dataset: str | None = None,
    artifact_sha256: str | None = None,
) -> list[MeasureRecord]:
    """The records in the owner's files that match every given filter."""
    rows = await session.scalars(
        select(ResultFile)
        .where(ResultFile.owner_id == owner_id)
        .order_by(ResultFile.created_at, ResultFile.id)
    )
    found = list(rows)

    def read() -> list[MeasureRecord]:
        # shortcut: a file swapped between the check and the read is not caught;
        # copy to a private place first if that ever matters.
        paths = [_checked(data_dir, row) for row in found]
        return query_records(
            paths,
            kpi_id=kpi_id,
            model_id=model_id,
            quantization=quantization,
            dataset=dataset,
            artifact_sha256=artifact_sha256,
        )

    return await asyncio.to_thread(read)
