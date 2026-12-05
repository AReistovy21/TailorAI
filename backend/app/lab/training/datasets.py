"""Training datasets: validated JSONL files in `<data dir>/training-datasets`."""

import hashlib
import json
import uuid
from pathlib import Path, PureWindowsPath
from typing import IO

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, NotFoundError, UnprocessableError
from app.lab.training.models import TrainingDataset
from app.lab.training.schemas import TrainingDatasetList, TrainingDatasetRead

MAX_BYTES = 50 * 1024 * 1024
FOLDER = "training-datasets"
ROLES = {"system", "user", "assistant"}


class DatasetInvalidError(UnprocessableError):
    def __init__(self, message: str) -> None:
        super().__init__("dataset_invalid", message)


class DatasetTooLargeError(DomainError):
    status = 413

    def __init__(self) -> None:
        super().__init__("dataset_too_large", "The dataset is larger than 50 MB.")


def _format_of(row: object) -> str | None:
    """`instruction`, `chat`, or None when the row has neither valid shape."""
    if not isinstance(row, dict):
        return None
    if "messages" in row:
        messages = row["messages"]
        ok = (
            isinstance(messages, list)
            and bool(messages)
            and all(
                isinstance(m, dict)
                and m.get("role") in ROLES
                and isinstance(m.get("content"), str)
                for m in messages
            )
        )
        return "chat" if ok else None
    if isinstance(row.get("prompt"), str) and isinstance(row.get("completion"), str):
        return "instruction"
    return None


def parse_jsonl(stream: IO[bytes]) -> tuple[str, int]:
    """(format, row count) of a UTF-8 JSONL stream; every line is checked."""
    fmt: str | None = None
    count = 0
    for number, raw in enumerate(stream, 1):
        try:
            row = json.loads(raw.decode("utf-8"))
        except ValueError:  # bad UTF-8, bad JSON or a blank line
            raise DatasetInvalidError(
                f"Invalid line {number}: not valid JSON."
            ) from None
        line_format = _format_of(row)
        if line_format is None:
            raise DatasetInvalidError(
                f"Invalid line {number}: needs prompt and completion strings, "
                "or a messages list of role and content."
            )
        if fmt not in (None, line_format):
            raise DatasetInvalidError(
                f"Invalid line {number}: mixes formats ({fmt} and {line_format})."
            )
        fmt = line_format
        count += 1
    if fmt is None:
        raise DatasetInvalidError("The file has no rows.")
    return fmt, count


def _save(stream: IO[bytes], target: Path) -> tuple[str, int]:
    """Copy to `target` in chunks, hashing; (sha256, size). Stops past the limit."""
    digest = hashlib.sha256()
    size = 0
    with target.open("wb") as out:
        while chunk := stream.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_BYTES:
                raise DatasetTooLargeError
            digest.update(chunk)
            out.write(chunk)
    return digest.hexdigest(), size


def _display_name(filename: str | None, name: str | None) -> str:
    if name:
        return name
    # The client path is only ever a label: reduce it to its last part.
    return (PureWindowsPath(filename or "").name or "dataset.jsonl")[:100]


async def import_dataset(
    session: AsyncSession,
    data_dir: Path,
    owner_id: uuid.UUID,
    stream: IO[bytes],
    filename: str | None,
    name: str | None,
) -> TrainingDatasetRead:
    dataset_id = uuid.uuid4()
    folder = data_dir / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{dataset_id}.jsonl"  # our own name, never the client's
    try:
        sha256, size = _save(stream, path)
        with path.open("rb") as saved:
            fmt, rows = parse_jsonl(saved)
        row = TrainingDataset(
            id=dataset_id,
            owner_id=owner_id,
            name=_display_name(filename, name),
            format=fmt,
            rows=rows,
            size_bytes=size,
            sha256=sha256,
            path=f"{FOLDER}/{path.name}",
        )
        session.add(row)
        await session.commit()
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    await session.refresh(row)
    return TrainingDatasetRead.model_validate(row)


async def list_datasets(
    session: AsyncSession, owner_id: uuid.UUID, limit: int, offset: int
) -> TrainingDatasetList:
    """The owner's datasets, newest first."""
    total = await session.scalar(
        select(func.count())
        .select_from(TrainingDataset)
        .where(TrainingDataset.owner_id == owner_id)
    )
    rows = await session.scalars(
        select(TrainingDataset)
        .where(TrainingDataset.owner_id == owner_id)
        .order_by(TrainingDataset.created_at.desc(), TrainingDataset.id)
        .limit(limit)
        .offset(offset)
    )
    return TrainingDatasetList(
        items=[TrainingDatasetRead.model_validate(r) for r in rows], total=total or 0
    )


async def get_dataset(
    session: AsyncSession, owner_id: uuid.UUID, dataset_id: uuid.UUID
) -> TrainingDataset:
    """One training dataset owned by `owner_id`, or 404."""
    row = await session.scalar(
        select(TrainingDataset).where(
            TrainingDataset.id == dataset_id,
            TrainingDataset.owner_id == owner_id,
        )
    )
    if row is None:
        raise NotFoundError("training_dataset_not_found", "Training dataset not found.")
    return row
