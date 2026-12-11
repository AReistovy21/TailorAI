"""Import an Obsidian vault (with Handwriting ink) from uploaded copies of its files."""

import asyncio
import io
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_settings.deps import user_ocr_ai
from app.core.errors import DomainError, UnprocessableError
from app.files import ink, obsidian_md, service
from app.files.models import FileEntry
from app.files.schemas import VaultNote, VaultResult, VaultSkipped
from app.notes.importer.extract import OcrFn
from app.notes.importer.ocr import guarded

MAX_FILES = 200
MAX_DEPTH = 8
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_INK_BYTES = 5 * 1024 * 1024
MAX_TOTAL_BYTES = 200 * 1024 * 1024
type OcrFactory = Callable[[str, str, str | None], OcrFn]
INK_DIR = ".handwriting"

_UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
_FRONTMATTER = re.compile(
    r"\A---[ \t]*\r?\n(?:(.*?)\r?\n)?---[ \t]*(?:\r?\n|\Z)", re.DOTALL
)
_ID_LINE = re.compile(rf"\s*handwriting-page-id:\s*({_UUID})\s*")


def check_paths(paths: list[str]) -> list[PurePosixPath]:
    """Every path must be a clean relative path inside the vault."""
    if not paths:
        raise UnprocessableError("no_files", "At least one file is required")
    if len(paths) > MAX_FILES:
        raise UnprocessableError("too_many_files", f"At most {MAX_FILES} files")
    result = []
    for raw in paths:
        parts = raw.split("/")
        if (
            not raw
            or "\\" in raw
            or "\x00" in raw
            or re.match(r"[A-Za-z]:", raw)
            or len(parts) > MAX_DEPTH
            or any(p in ("", ".", "..") for p in parts)
        ):
            raise UnprocessableError("invalid_path", f"Invalid path: {raw[:100]!r}")
        result.append(PurePosixPath(raw))
    return result


def split_frontmatter(text: str) -> tuple[str, str | None]:
    """The note without its `handwriting-page-id` line, and that id if present."""
    match = _FRONTMATTER.match(text)
    if match is None:
        return text, None
    lines = (match.group(1) or "").split("\n")
    kept, page_id = [], None
    for line in lines:
        found = _ID_LINE.fullmatch(line.rstrip("\r"))
        if found and page_id is None:
            page_id = found.group(1).lower()
        else:
            kept.append(line)
    if page_id is None:
        return text, None
    rest = text[match.end() :]
    if not any(line.strip() for line in kept):
        return rest, page_id
    return "---\n" + "\n".join(kept) + "\n---\n" + rest, page_id


@dataclass
class _Run:
    session: AsyncSession
    user_id: uuid.UUID
    data_dir: Path
    ocr: OcrFn | None
    folders: dict[tuple[str, ...], FileEntry] = field(default_factory=dict)
    created: int = 0
    notes: list[VaultNote] = field(default_factory=list)
    skipped: list[VaultSkipped] = field(default_factory=list)

    def skip(self, path: str, reason: str) -> None:
        self.skipped.append(VaultSkipped(path=path, reason=reason))

    async def folder(
        self, parts: tuple[str, ...], root: uuid.UUID | None
    ) -> FileEntry | None:
        """The folder for these parts, created if needed; None for the root."""
        if not parts:
            return (
                await service.get_entry(self.session, self.user_id, root)
                if root
                else None
            )
        key = tuple(p.lower() for p in parts)
        if key not in self.folders:
            parent = await self.folder(parts[:-1], root)
            rel = f"{parent.rel_path}/{parts[-1]}" if parent else parts[-1]
            entry = await service.find_by_rel(self.session, self.user_id, rel)
            if entry is None:
                entry = await service.create_folder(
                    self.session,
                    self.user_id,
                    self.data_dir,
                    parent.id if parent else None,
                    parts[-1],
                )
                self.created += 1
            elif entry.kind != "folder":
                raise UnprocessableError(
                    "name_taken", "A file has the name of this folder"
                )
            self.folders[key] = entry
        return self.folders[key]

    async def read_ink(self, raw: bytes) -> list[bytes] | str:
        """PNG pages of the ink, or the item status when there is none."""
        if len(raw) > MAX_INK_BYTES:
            return "ink_failed"
        try:
            pages = await asyncio.to_thread(ink.render, raw)
        except ink.InkError:
            return "ink_failed"
        return pages or "no_ink"

    async def transcribe(self, pages: list[bytes]) -> str | None:
        """Text of every page, one OCR call after the other; None if the OCR fails."""
        assert self.ocr is not None
        texts = []
        try:
            for page in pages:
                texts.append((await self.ocr(page, "image/png")).strip())
        except DomainError:
            return None
        return "\n\n".join(t for t in texts if t)

    async def save_note(
        self,
        path: PurePosixPath,
        parent: FileEntry | None,
        text: str,
        raw_ink: bytes | None,
    ) -> None:
        body, page_id = split_frontmatter(text)
        body = obsidian_md.to_markdown(body)
        status = "no_ink"
        pages: list[bytes] = []
        if page_id is not None and raw_ink is not None:
            result = await self.read_ink(raw_ink)
            status, pages = (
                (result, []) if isinstance(result, str) else ("ocr_done", result)
            )
        if pages and self.ocr is None:
            status = "ocr_unavailable"
        elif pages:
            transcript = await self.transcribe(pages)
            if transcript is None:
                status = "ocr_failed"
            else:
                body = f"{body.rstrip()}\n\n" if body.strip() else ""
                body += f"<!-- handwriting:{page_id} -->\n{transcript}"
        parent_id = parent.id if parent else None
        try:
            entry = await service.create_document(
                self.session, self.user_id, self.data_dir, parent_id, path.name, body
            )
        except DomainError as error:
            self.skip(str(path), error.code)
            return
        self.notes.append(VaultNote(path=str(path), id=entry.id, kind="md", ink=status))
        for n, page in enumerate(pages, 1):
            label = "scrittura" if n == 1 else f"scrittura {n}"
            name = f"{path.stem[:70]} ({label}).png"
            try:
                await service.save_image(
                    self.session,
                    self.user_id,
                    self.data_dir,
                    parent_id,
                    name,
                    io.BytesIO(page),
                )
            except DomainError:
                continue  # the note is already saved; the picture is a copy

    async def save_file(
        self, path: PurePosixPath, parent: FileEntry | None, data: bytes, kind: str
    ) -> None:
        save = service.save_pdf if kind == "pdf" else service.save_image
        try:
            entry = await save(
                self.session,
                self.user_id,
                self.data_dir,
                parent.id if parent else None,
                path.name,
                io.BytesIO(data),
            )
        except DomainError as error:
            self.skip(str(path), error.code)
            return
        self.notes.append(
            VaultNote(path=str(path), id=entry.id, kind=kind, ink="no_ink")
        )


async def check_parent(
    session: AsyncSession, user_id: uuid.UUID, parent_id: uuid.UUID | None
) -> None:
    if parent_id is None:
        return
    root = await service.get_entry(session, user_id, parent_id)
    if root.kind != "folder":
        raise UnprocessableError("parent_not_folder", "The parent is not a folder")


async def user_ocr(session: AsyncSession, factory: OcrFactory) -> OcrFn | None:
    """The OCR of the user's settings, or None when none is configured."""
    ai = await user_ocr_ai(session)
    return None if ai is None else guarded(factory(ai.provider, ai.model, ai.key))


async def import_vault(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    parent_id: uuid.UUID | None,
    files: list[tuple[PurePosixPath, bytes]],
    ocr: OcrFn | None,
) -> VaultResult:
    await check_parent(session, user_id, parent_id)
    run = _Run(session, user_id, data_dir, ocr)
    inks: dict[str, bytes] = {}
    used: set[str] = set()
    for path, data in files:
        if path.parts[0] == INK_DIR and len(path.parts) == 2 and path.suffix == ".json":
            inks[path.stem.lower()] = data
    for path, data in files:
        text = str(path)
        if path.parts[0] == INK_DIR and len(path.parts) == 2 and path.suffix == ".json":
            continue
        if any(p.startswith(".") for p in path.parts[:-1]):
            run.skip(text, "hidden_folder")
            continue
        if path.name.startswith("."):
            run.skip(text, "hidden_file")
            continue
        kind = service.supported_kind(path.name)
        if kind is None:
            run.skip(text, "unsupported_kind")
            continue
        try:
            parent = await run.folder(path.parts[:-1], parent_id)
            rel = f"{parent.rel_path}/{path.name}" if parent else path.name
            if await service.find_by_rel(session, user_id, rel) is not None:
                run.skip(text, "name_taken")
                continue
            if kind != "md":
                await run.save_file(path, parent, data, kind)
                continue
            try:
                content = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                run.skip(text, "file_not_text")
                continue
            page_id = split_frontmatter(content)[1]
            if page_id and page_id in inks:
                used.add(page_id)
            await run.save_note(path, parent, content, inks.get(page_id or ""))
        except DomainError as error:
            run.skip(text, error.code)
    for stem in sorted(inks.keys() - used):
        run.skip(f"{INK_DIR}/{stem}.json", "orphan_ink")
    return VaultResult(folders=run.created, notes=run.notes, skipped=run.skipped)
