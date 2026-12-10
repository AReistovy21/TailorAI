"""The job that reads scanned PDFs with the user's own OCR model into `doc_text`."""

import asyncio
import uuid
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import DomainError, UnprocessableError
from app.core.jobs.runner import JobContext, JobFailure, JobHandler
from app.files import service
from app.files.paths import safe_path
from app.files.service import user_root
from app.notes.importer.extract import OcrFn

JOB_KIND = "ocr_pdf"
MAX_IDS = 10


async def pdfs_to_read(
    session: AsyncSession, user_id: uuid.UUID, ids: list[uuid.UUID]
) -> list[uuid.UUID]:
    """The owner's pdf entries among `ids` that still have no text."""
    todo = []
    for entry_id in dict.fromkeys(ids):
        entry = await service.get_entry(session, user_id, entry_id)
        if entry.kind != "pdf":
            raise UnprocessableError("wrong_kind", "This is not a pdf file")
        if not (entry.doc_text or "").strip():
            todo.append(entry.id)
    return todo


async def _read_one(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    entry_id: uuid.UUID,
    ocr: OcrFn,
) -> bool:
    entry = await service.get_entry(session, user_id, entry_id)
    data = await asyncio.to_thread(
        safe_path(user_root(data_dir, user_id), entry.rel_path).read_bytes
    )
    text = (await ocr(data, "application/pdf")).strip()
    entry.doc_text = text or None
    await session.commit()
    return bool(text)


def make_handler(
    sessions: async_sessionmaker[AsyncSession],
    ocr: OcrFn,
    user_id: uuid.UUID,
    data_dir: Path,
    ids: list[uuid.UUID],
) -> JobHandler:
    """The job: it holds the OCR model in memory only, never in the job row."""

    async def one(entry_id: uuid.UUID) -> bool:
        async with sessions() as session:
            return await _read_one(session, user_id, data_dir, entry_id, ocr)

    def run(ctx: JobContext) -> None:
        for done, entry_id in enumerate(ids):
            if ctx.is_cancelled():
                return
            ctx.set_progress(
                100 * done // len(ids), f"Reading PDF {done + 1}/{len(ids)}"
            )
            try:
                found = asyncio.run(one(entry_id))
            except DomainError as error:
                raise JobFailure(error.code, error.message) from None
            except OSError:
                raise JobFailure("file_missing", "A PDF is missing on disk") from None
            ctx.log(
                f"PDF {done + 1}/{len(ids)}: {'text found' if found else 'no text'}"
            )

    return run
