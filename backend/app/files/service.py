"""Folders and files of one user on disk. Every function takes the owner id."""

import hashlib
import os
import shutil
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import ColumnElement, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.like import BACKSLASH, contains_pattern
from app.files.models import FileEntry
from app.files.paths import safe_path, validate_name
from app.notes.importer.extract import extract_pdf_text

MAX_MD_BYTES = 2 * 1024 * 1024
MAX_PDF_BYTES = 50 * 1024 * 1024
_PDF_MAGIC = b"%PDF-"
MAX_IMAGE_BYTES = 10 * 1024 * 1024
IMAGE_MIMES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}
_KINDS = {".md": "md", ".pdf": "pdf"} | dict.fromkeys(IMAGE_MIMES, "image")


def user_root(data_dir: Path, user_id: uuid.UUID) -> Path:
    root = data_dir / "files" / str(user_id)
    root.mkdir(parents=True, exist_ok=True)
    return root


def _kind_for(name: str) -> str:
    kind = _KINDS.get(Path(name).suffix.lower())
    if kind is None:
        raise UnprocessableError(
            "unsupported_extension",
            "Only .md, .pdf and png, jpg, gif, webp files are allowed",
        )
    return kind


def supported_kind(name: str) -> str | None:
    """md, pdf or image from the extension; None when the Files feature refuses it."""
    return _KINDS.get(Path(name).suffix.lower())


async def find_by_rel(
    session: AsyncSession, user_id: uuid.UUID, rel: str
) -> FileEntry | None:
    """The entry at this path, compared without case."""
    return await session.scalar(
        select(FileEntry).where(
            FileEntry.user_id == user_id, func.lower(FileEntry.rel_path) == rel.lower()
        )
    )


def _mime_of(name: str) -> str | None:
    return IMAGE_MIMES.get(Path(name).suffix.lower())


def _join(parent: FileEntry | None, name: str) -> str:
    return name if parent is None else f"{parent.rel_path}/{name}"


async def get_entry(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID
) -> FileEntry:
    entry = await session.get(FileEntry, entry_id)
    if entry is None or entry.user_id != user_id:
        raise NotFoundError("file_not_found", "File or folder not found")
    return entry


def visible_clause(user_id: uuid.UUID) -> ColumnElement[bool]:
    """Own flag off and no hidden ancestor folder; the one rule every consumer uses."""
    ancestor = aliased(FileEntry)
    hidden_above = (
        select(ancestor.id)
        .where(
            ancestor.user_id == user_id,
            ancestor.kind == "folder",
            ancestor.hidden.is_(True),
            func.starts_with(FileEntry.rel_path, ancestor.rel_path + "/"),
        )
        .exists()
    )
    return FileEntry.hidden.is_(False) & ~hidden_above


async def hidden_ids(
    session: AsyncSession, user_id: uuid.UUID, ids: list[uuid.UUID]
) -> set[uuid.UUID]:
    """Those of `ids` that are effectively hidden (own flag or a hidden ancestor)."""
    if not ids:
        return set()
    rows = await session.scalars(
        select(FileEntry.id).where(
            FileEntry.user_id == user_id,
            FileEntry.id.in_(ids),
            ~visible_clause(user_id),
        )
    )
    return set(rows)


async def get_visible_entry(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID
) -> FileEntry:
    """`get_entry` for consumers other than the Files page: hidden is not found."""
    entry = await get_entry(session, user_id, entry_id)
    if await hidden_ids(session, user_id, [entry.id]):
        raise NotFoundError("file_not_found", "File or folder not found")
    return entry


async def set_hidden(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID, hidden: bool
) -> FileEntry:
    entry = await get_entry(session, user_id, entry_id)
    entry.hidden = hidden
    await session.commit()
    await session.refresh(entry)
    return entry


async def _folder(
    session: AsyncSession, user_id: uuid.UUID, folder_id: uuid.UUID | None
) -> FileEntry | None:
    if folder_id is None:
        return None
    folder = await get_entry(session, user_id, folder_id)
    if folder.kind != "folder":
        raise UnprocessableError("parent_not_folder", "The parent is not a folder")
    return folder


async def _check_free(session: AsyncSession, user_id: uuid.UUID, rel: str) -> None:
    taken = await session.scalar(
        select(FileEntry.id).where(
            FileEntry.user_id == user_id, func.lower(FileEntry.rel_path) == rel.lower()
        )
    )
    if taken is not None:
        raise ConflictError("name_taken", "That name is already used here")


def _disk_error(error: OSError) -> UnprocessableError:
    return UnprocessableError("disk_error", f"Could not change the file: {error}")


async def list_children(
    session: AsyncSession,
    user_id: uuid.UUID,
    parent_id: uuid.UUID | None,
    limit: int = 50,
    offset: int = 0,
    kind: str | None = None,
    recursive: bool = False,
    extra: ColumnElement[bool] | None = None,
) -> tuple[list[FileEntry], int]:
    """Children of a folder; `recursive` lists every depth under it (or all)."""
    folder = await _folder(session, user_id, parent_id)
    where: list[ColumnElement[bool]] = [FileEntry.user_id == user_id]
    if not recursive:
        where.append(
            FileEntry.parent_id.is_(None)
            if parent_id is None
            else FileEntry.parent_id == parent_id
        )
    elif folder is not None:
        where.append(
            FileEntry.rel_path.startswith(f"{folder.rel_path}/", autoescape=True)
        )
    if kind is not None:
        where.append(FileEntry.kind == kind)
    if extra is not None:
        where.append(extra)
    total = await session.scalar(
        select(func.count()).select_from(FileEntry).where(*where)
    )
    order = (
        func.lower(FileEntry.rel_path)
        if recursive
        else case((FileEntry.kind == "folder", 0), else_=1)
    )
    rows = await session.scalars(
        select(FileEntry)
        .where(*where)
        .order_by(order, func.lower(FileEntry.name))
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def create_folder(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    parent_id: uuid.UUID | None,
    name: str,
) -> FileEntry:
    validate_name(name)
    parent = await _folder(session, user_id, parent_id)
    rel = _join(parent, name)
    await _check_free(session, user_id, rel)
    entry = FileEntry(
        user_id=user_id, parent_id=parent_id, name=name, rel_path=rel, kind="folder"
    )
    session.add(entry)
    await session.flush()
    try:
        safe_path(user_root(data_dir, user_id), rel).mkdir()
    except OSError as error:
        await session.rollback()
        raise _disk_error(error) from error
    await session.commit()
    await session.refresh(entry)
    return entry


def _encode_md(content: str) -> bytes:
    data = content.encode()
    if len(data) > MAX_MD_BYTES:
        raise UnprocessableError("file_too_large", "A .md file is limited to 2 MiB")
    return data


def _write_atomic(path: Path, data: bytes) -> None:
    tmp = path.parent / f".write-{uuid.uuid4().hex}.tmp"
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


async def create_document(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    parent_id: uuid.UUID | None,
    name: str,
    content: str,
) -> FileEntry:
    validate_name(name)
    if _kind_for(name) != "md":
        raise UnprocessableError("unsupported_extension", "Documents must end in .md")
    data = _encode_md(content)
    parent = await _folder(session, user_id, parent_id)
    rel = _join(parent, name)
    await _check_free(session, user_id, rel)
    entry = FileEntry(
        user_id=user_id,
        parent_id=parent_id,
        name=name,
        rel_path=rel,
        kind="md",
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )
    session.add(entry)
    await session.flush()
    try:
        _write_atomic(safe_path(user_root(data_dir, user_id), rel), data)
    except OSError as error:
        await session.rollback()
        raise _disk_error(error) from error
    await session.commit()
    await session.refresh(entry)
    return entry


async def _file_of_kind(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID, kind: str
) -> FileEntry:
    entry = await get_entry(session, user_id, entry_id)
    if entry.kind != kind:
        raise UnprocessableError("wrong_kind", f"This is not a {kind} file")
    return entry


async def read_md(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, entry_id: uuid.UUID
) -> str:
    entry = await _file_of_kind(session, user_id, entry_id, "md")
    path = safe_path(user_root(data_dir, user_id), entry.rel_path)
    try:
        if path.stat().st_size > MAX_MD_BYTES:
            raise UnprocessableError("file_too_large", "The file is over 2 MiB")
        return path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError as error:
        raise NotFoundError("file_missing", "The file is missing on disk") from error


async def write_md(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    entry_id: uuid.UUID,
    content: str,
    modified_by: uuid.UUID | None = None,
) -> FileEntry:
    """Write the owner's file; `modified_by` is a grantee when the write is shared."""
    entry = await _file_of_kind(session, user_id, entry_id, "md")
    data = _encode_md(content)
    try:
        _write_atomic(safe_path(user_root(data_dir, user_id), entry.rel_path), data)
    except OSError as error:
        raise _disk_error(error) from error
    entry.size = len(data)
    entry.sha256 = hashlib.sha256(data).hexdigest()
    entry.modified_by_id = modified_by or user_id
    await session.commit()
    await session.refresh(entry)
    return entry


def _sniff_image(head: bytes) -> str | None:
    """Real image mimetype from the magic bytes (SVG is not accepted)."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def _stream_to(
    tmp: Path,
    stream: BinaryIO,
    cap: int,
    first_chunk_ok: Callable[[bytes], bool],
    invalid: UnprocessableError,
    too_large: UnprocessableError,
) -> tuple[int, str]:
    """Copy to `tmp` in chunks, checking the magic bytes and the size cap."""
    digest, size = hashlib.sha256(), 0
    with tmp.open("wb") as out:
        while chunk := stream.read(1024 * 1024):
            if size == 0 and not first_chunk_ok(chunk):
                raise invalid
            size += len(chunk)
            if size > cap:
                raise too_large
            digest.update(chunk)
            out.write(chunk)
    if size == 0:
        raise invalid
    return size, digest.hexdigest()


def _pdf_text(path: Path) -> str:
    try:
        return extract_pdf_text(path.read_bytes())
    except UnprocessableError as error:
        raise UnprocessableError(
            "invalid_pdf", "The file is not a valid PDF"
        ) from error


async def _free_name(
    session: AsyncSession, user_id: uuid.UUID, parent: FileEntry | None, name: str
) -> str:
    """`name`, or `stem-1.ext`, `stem-2.ext`... when it is taken."""
    path = Path(name)
    candidate, n = name, 0
    while await session.scalar(
        select(FileEntry.id).where(
            FileEntry.user_id == user_id,
            func.lower(FileEntry.rel_path) == _join(parent, candidate).lower(),
        )
    ):
        n += 1
        candidate = f"{path.stem}-{n}{path.suffix}"
    return candidate


async def _save_upload(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    parent_id: uuid.UUID | None,
    name: str,
    stream: BinaryIO,
    kind: str,
    cap: int,
    first_chunk_ok: Callable[[bytes], bool],
    invalid: UnprocessableError,
    too_large: UnprocessableError,
    text_of: Callable[[Path], str | None],
    rename_if_taken: bool = False,
) -> FileEntry:
    validate_name(name)
    if _kind_for(name) != kind:
        raise UnprocessableError(
            "unsupported_extension", f"This upload is not a {kind} file name"
        )
    parent = await _folder(session, user_id, parent_id)
    if rename_if_taken:
        name = await _free_name(session, user_id, parent, name)
    rel = _join(parent, name)
    await _check_free(session, user_id, rel)
    dest = safe_path(user_root(data_dir, user_id), rel)
    tmp = dest.parent / f".upload-{uuid.uuid4().hex}.tmp"
    try:
        size, sha = _stream_to(tmp, stream, cap, first_chunk_ok, invalid, too_large)
        entry = FileEntry(
            user_id=user_id,
            parent_id=parent_id,
            name=name,
            rel_path=rel,
            kind=kind,
            size=size,
            sha256=sha,
            doc_text=text_of(tmp),
        )
        session.add(entry)
        await session.flush()
        os.replace(tmp, dest)
    except OSError as error:
        await session.rollback()
        raise _disk_error(error) from error
    except BaseException:
        await session.rollback()
        raise
    finally:
        tmp.unlink(missing_ok=True)
    await session.commit()
    await session.refresh(entry)
    return entry


async def save_pdf(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    parent_id: uuid.UUID | None,
    name: str,
    stream: BinaryIO,
) -> FileEntry:
    return await _save_upload(
        session,
        user_id,
        data_dir,
        parent_id,
        name,
        stream,
        "pdf",
        MAX_PDF_BYTES,
        lambda head: head.startswith(_PDF_MAGIC),
        UnprocessableError("invalid_pdf", "The file is not a PDF"),
        UnprocessableError("file_too_large", "A PDF is limited to 50 MiB"),
        _pdf_text,
    )


async def save_image(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    parent_id: uuid.UUID | None,
    name: str,
    stream: BinaryIO,
) -> FileEntry:
    expected = _mime_of(name)
    return await _save_upload(
        session,
        user_id,
        data_dir,
        parent_id,
        name,
        stream,
        "image",
        MAX_IMAGE_BYTES,
        lambda head: _sniff_image(head) == expected,
        UnprocessableError("invalid_image", "The file is not a valid image"),
        UnprocessableError("file_too_large", "An image is limited to 10 MiB"),
        lambda _path: None,
        rename_if_taken=True,
    )


async def read_text(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID
) -> str:
    entry = await _file_of_kind(session, user_id, entry_id, "pdf")
    return entry.doc_text or ""


async def file_path(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, entry_id: uuid.UUID
) -> tuple[FileEntry, Path]:
    entry = await get_entry(session, user_id, entry_id)
    if entry.kind == "folder":
        raise UnprocessableError("not_a_file", "A folder cannot be downloaded")
    path = safe_path(user_root(data_dir, user_id), entry.rel_path)
    if not path.is_file():
        raise NotFoundError("file_missing", "The file is missing on disk")
    return entry, path


async def _relocate(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    entry: FileEntry,
    parent: FileEntry | None,
    name: str,
) -> FileEntry:
    old_rel, new_rel = entry.rel_path, _join(parent, name)
    if new_rel == old_rel:
        return entry
    await _check_free(session, user_id, new_rel)
    root = user_root(data_dir, user_id)
    old_path, new_path = safe_path(root, old_rel), safe_path(root, new_rel)
    if entry.kind == "folder":
        descendants = await session.scalars(
            select(FileEntry).where(
                FileEntry.user_id == user_id,
                FileEntry.rel_path.startswith(old_rel + "/", autoescape=True),
            )
        )
        for child in descendants:
            child.rel_path = new_rel + child.rel_path[len(old_rel) :]
    entry.name, entry.rel_path = name, new_rel
    entry.parent_id = parent.id if parent else None
    entry.modified_by_id = user_id
    await session.flush()
    try:
        old_path.rename(new_path)
    except OSError as error:
        await session.rollback()
        raise _disk_error(error) from error
    await session.commit()
    await session.refresh(entry)
    return entry


async def rename(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    entry_id: uuid.UUID,
    name: str,
) -> FileEntry:
    validate_name(name)
    entry = await get_entry(session, user_id, entry_id)
    if entry.kind != "folder" and (
        _kind_for(name) != entry.kind
        or (entry.kind == "image" and _mime_of(name) != _mime_of(entry.name))
    ):  # an image keeps its real format: the inline mimetype comes from the name
        raise UnprocessableError("unsupported_extension", "Keep the file extension")
    parent = await _folder(session, user_id, entry.parent_id)
    return await _relocate(session, user_id, data_dir, entry, parent, name)


async def move(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    entry_id: uuid.UUID,
    parent_id: uuid.UUID | None,
) -> FileEntry:
    entry = await get_entry(session, user_id, entry_id)
    parent = await _folder(session, user_id, parent_id)
    if parent is not None and (
        parent.id == entry.id or parent.rel_path.startswith(entry.rel_path + "/")
    ):
        raise UnprocessableError("invalid_move", "A folder cannot move into itself")
    return await _relocate(session, user_id, data_dir, entry, parent, entry.name)


async def delete(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, entry_id: uuid.UUID
) -> None:
    entry = await get_entry(session, user_id, entry_id)
    path = safe_path(user_root(data_dir, user_id), entry.rel_path)
    is_folder = entry.kind == "folder"
    await session.delete(entry)  # children go with it: ON DELETE CASCADE
    await session.flush()
    try:
        if is_folder:
            shutil.rmtree(path)
        else:
            path.unlink()
    except FileNotFoundError:
        pass
    except OSError as error:
        await session.rollback()
        raise _disk_error(error) from error
    await session.commit()


async def search_names(
    session: AsyncSession,
    user_id: uuid.UUID,
    query: str,
    limit: int,
    folders_only: bool,
) -> list[tuple[FileEntry, str | None]]:
    """Entries whose name contains the text, each with its parent folder's name."""
    pattern = contains_pattern(query)
    where = [
        FileEntry.user_id == user_id,
        FileEntry.name.ilike(pattern, escape=BACKSLASH),
        visible_clause(user_id),
    ]
    if folders_only:
        where.append(FileEntry.kind == "folder")
    rows = list(
        await session.scalars(
            select(FileEntry)
            .where(*where)
            .order_by(
                case((FileEntry.kind == "folder", 0), else_=1),
                func.lower(FileEntry.name),
            )
            .limit(limit)
        )
    )
    parent_ids = {r.parent_id for r in rows if r.parent_id is not None}
    names: dict[uuid.UUID, str] = {}
    if parent_ids:
        parents = await session.execute(
            select(FileEntry.id, FileEntry.name).where(
                FileEntry.user_id == user_id, FileEntry.id.in_(parent_ids)
            )
        )
        names = {pid: name for pid, name in parents}
    return [(r, names.get(r.parent_id) if r.parent_id else None) for r in rows]


@dataclass(frozen=True)
class SourceText:
    """The text of one md or pdf file, as Tutor, Exams and Graph read it."""

    id: uuid.UUID
    title: str
    text: str
    path: str


def title_of(name: str) -> str:
    """The file name without its extension."""
    return Path(name).stem


def _md_text(root: Path, entry: FileEntry) -> str | None:
    """The text of a .md file (UTF-8, cut at the size limit); None when unreadable."""
    try:
        with safe_path(root, entry.rel_path).open("rb") as handle:
            return handle.read(MAX_MD_BYTES).decode("utf-8", errors="replace")
    except (OSError, UnprocessableError):
        return None


def _stored_pdf_text(root: Path, entry: FileEntry) -> str:
    """Stored text of a pdf; files saved before the text was stored are read from disk."""
    if entry.doc_text:
        return entry.doc_text
    try:
        return _pdf_text(safe_path(root, entry.rel_path))
    except (OSError, UnprocessableError):
        return ""


def _source(root: Path, entry: FileEntry, max_chars: int | None) -> SourceText | None:
    text = _stored_pdf_text(root, entry) if entry.kind == "pdf" else _md_text(root, entry)
    if text is None:
        return None
    return SourceText(entry.id, title_of(entry.name), text[:max_chars], entry.rel_path)


async def _files_under(
    session: AsyncSession, user_id: uuid.UUID, entry: FileEntry
) -> list[FileEntry]:
    if entry.kind in ("md", "pdf"):
        return [entry]
    if entry.kind != "folder":
        raise NotFoundError("file_not_found", "File or folder not found")
    rows = await session.scalars(
        select(FileEntry)
        .where(
            FileEntry.user_id == user_id,
            FileEntry.kind.in_(("md", "pdf")),
            FileEntry.rel_path.startswith(f"{entry.rel_path}/", autoescape=True),
            visible_clause(user_id),
        )
        .order_by(func.lower(FileEntry.rel_path))
    )
    return list(rows)


async def load_sources(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    ids: list[uuid.UUID] | None = None,
    *,
    max_chars: int | None = None,
    strict: bool = True,
) -> list[SourceText]:
    """Text of the user's md and pdf files: all of them, or the listed ids.

    A folder id stands for the md and pdf files under it. An id that is not the
    user's, is hidden, or is an image, is `file_not_found`; with `strict=False` such
    ids are skipped (a file deleted after an exam was made). A .md missing on disk
    is skipped.
    """
    if ids is None:
        rows = await session.scalars(
            select(FileEntry)
            .where(
                FileEntry.user_id == user_id,
                FileEntry.kind.in_(("md", "pdf")),
                visible_clause(user_id),
            )
            .order_by(FileEntry.created_at, FileEntry.id)
        )
        entries = list(rows)
    else:
        entries = []
        for entry_id in dict.fromkeys(ids):
            try:
                found = await _files_under(
                    session,
                    user_id,
                    await get_visible_entry(session, user_id, entry_id),
                )
            except NotFoundError:
                if strict:
                    raise
                continue
            entries += found
    root = user_root(data_dir, user_id)
    sources = (_source(root, e, max_chars) for e in dict.fromkeys(entries))
    return [s for s in sources if s is not None]


_SCAN_LIMIT = 500  # md files read from disk per search; a full-text index comes later


async def search_sources(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    query: str,
    limit: int = 5,
) -> list[SourceText]:
    """md and pdf files with a word of the query in path or text, best first."""
    words = [w for w in query.lower().split() if len(w) > 2][:8]
    if not words:
        return []
    patterns = [contains_pattern(w) for w in words]
    pdf_hits = set(
        await session.scalars(
            select(FileEntry.id).where(
                FileEntry.user_id == user_id,
                FileEntry.kind == "pdf",
                visible_clause(user_id),
                or_(*(FileEntry.doc_text.ilike(p, escape=BACKSLASH) for p in patterns)),
            )
        )
    )
    rows = await session.scalars(
        select(FileEntry)
        .where(
            FileEntry.user_id == user_id,
            FileEntry.kind.in_(("md", "pdf")),
            visible_clause(user_id),
        )
        .order_by(FileEntry.updated_at.desc())
        .limit(_SCAN_LIMIT)
    )
    root = user_root(data_dir, user_id)
    scored: list[tuple[int, SourceText]] = []
    for entry in rows:
        found: SourceText | None = (
            SourceText(entry.id, title_of(entry.name), "", entry.rel_path)
            if entry.kind == "pdf" and entry.id not in pdf_hits
            else _source(root, entry, None)
        )
        if found is None:
            continue
        source = found
        haystack = f"{entry.rel_path} {source.text}".lower()
        if score := sum(w in haystack for w in words):
            scored.append((score, source))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [s for _, s in scored[:limit]]


async def search_content(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    query: str,
    limit: int,
    skip: set[uuid.UUID],
) -> list[tuple[FileEntry, str]]:
    """md files whose text holds the query, with 120 characters around the match."""
    needle = query.lower()
    rows = await session.scalars(
        select(FileEntry)
        .where(
            FileEntry.user_id == user_id,
            FileEntry.kind == "md",
            FileEntry.id.not_in(skip),
            visible_clause(user_id),
        )
        .order_by(FileEntry.updated_at.desc())
        .limit(_SCAN_LIMIT)
    )
    root, hits = user_root(data_dir, user_id), []
    for entry in rows:
        text = _md_text(root, entry)
        at = -1 if text is None else text.lower().find(needle)
        if text is None or at < 0:
            continue
        start = max(0, at - (120 - len(needle)) // 2)
        hits.append((entry, " ".join(text[start : start + 120].split())))
        if len(hits) == limit:
            break
    return hits
