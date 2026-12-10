"""Keep the user's visible md and pdf files in the Knowledge Base."""

import hashlib
import uuid
from collections.abc import Collection
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.files import service as files
from app.files.models import FileEntry
from app.files.paths import safe_path
from app.knowledge.store import MD, PDF, KnowledgeStore

MAX_CHARS = 200_000
# Vision parsing is billed per page: bound what one user can send (owner pays).
MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_PDFS = 100
MAX_MDS = 1000


def _sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


async def reconcile(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    store: KnowledgeStore,
    *,
    pending: Collection[str] = (),
) -> set[str]:
    """Make the store match the visible files; returns the kinds still to ingest.

    `pending` are kinds whose ingestion was refused earlier (a job was running).
    """
    root = files.user_root(data_dir, user_id)
    rows = await session.scalars(
        select(FileEntry)
        .where(
            FileEntry.user_id == user_id,
            FileEntry.kind.in_((MD, PDF)),
            files.visible_clause(user_id),
        )
        .order_by(FileEntry.updated_at.desc())
    )
    # kind -> file id -> (version, text or path)
    wanted: dict[str, dict[str, tuple[str, str | Path]]] = {MD: {}, PDF: {}}
    for entry in rows:
        if entry.kind == MD:
            text = (files._md_text(root, entry) or "")[:MAX_CHARS]  # noqa: SLF001
            if text.strip() and len(wanted[MD]) < MAX_MDS:
                version = hashlib.sha256(text.encode()).hexdigest()
                wanted[MD][str(entry.id)] = (version, text)
            continue
        path = safe_path(root, entry.rel_path)
        if (
            path.is_file()
            and path.stat().st_size <= MAX_PDF_BYTES
            and len(wanted[PDF]) < MAX_PDFS
        ):
            wanted[PDF][str(entry.id)] = (entry.sha256 or _sha256_of(path), path)
    changed = set(pending)
    for kind, want in wanted.items():
        have = await store.list_files(user_id, kind)
        for file_id, (version, payload) in want.items():
            if have.get(file_id) == version:
                continue
            if isinstance(payload, Path):
                await store.put_pdf(user_id, file_id, payload, version)
            else:
                await store.put_text(user_id, file_id, payload, version)
            changed.add(kind)
        for file_id in have.keys() - want.keys():
            await store.delete(user_id, file_id, kind)
            changed.add(kind)
    return await store.start_ingestion(changed) if changed else set()
