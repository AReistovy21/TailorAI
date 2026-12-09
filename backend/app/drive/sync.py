"""The sync job: walk the chosen Drive folder and mirror it into Files, one way."""

import asyncio
import time
import uuid
from collections import deque
from collections.abc import Awaitable, Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import SpooledTemporaryFile
from typing import BinaryIO, cast

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.crypto import TokenCipher
from app.core.errors import ConflictError, DomainError
from app.core.jobs.runner import JobContext, JobFailure, JobHandler
from app.drive import client, service
from app.drive.client import DriveConfig, DriveHttp, DriveHttpError
from app.drive.models import DriveFile, DriveSync
from app.drive.names import fit, sanitize_name
from app.files import service as files

# Re-exported: the name rules live in app.drive.names.
__all__ = ["make_handler", "sanitize_name"]

MAX_FILES = 500
MAX_DEPTH = 6
MAX_FOLDERS = 200
MAX_BYTES = 1024 * 1024 * 1024
MAX_SECONDS = 30 * 60
_DOC_MIME = "application/vnd.google-apps.document"
_IMAGE_EXTS = {
    "image/png": {".png"},
    "image/jpeg": {".jpg", ".jpeg"},
    "image/gif": {".gif"},
    "image/webp": {".webp"},
}


@dataclass(frozen=True)
class Plan:
    kind: str
    exts: frozenset[str]
    default_ext: str
    cap: int
    export_as: str | None = None


def plan_for(item: dict[str, str]) -> Plan | None:
    """How to store a Drive file, or None when its type is not synced."""
    mime, name = item.get("mimeType", ""), item.get("name", "").lower()
    md = Plan("md", frozenset({".md"}), ".md", files.MAX_MD_BYTES)
    if mime == _DOC_MIME:  # markdown export is not available everywhere
        return Plan("md", md.exts, ".md", files.MAX_MD_BYTES, "text/plain")
    if mime == "text/markdown" or name.endswith(".md"):
        return md
    if mime == "application/pdf":
        return Plan("pdf", frozenset({".pdf"}), ".pdf", files.MAX_PDF_BYTES)
    if mime in _IMAGE_EXTS:
        exts = _IMAGE_EXTS[mime]
        return Plan("image", frozenset(exts), min(exts), files.MAX_IMAGE_BYTES)
    return None


def _file_name(raw: str, plan: Plan, n: int = 0) -> str:
    """A valid name with an extension of the plan; `-n` before it when n > 0."""
    name = sanitize_name(raw) or "drive-file"
    stem = name
    for ext in plan.exts:
        if name.lower().endswith(ext):
            stem = name[: -len(ext)]
    ext = name[len(stem) :] or plan.default_ext
    suffix = f"-{n}" if n else ""
    return fit(stem.strip(". "), suffix + ext)


class _TooBig(Exception):
    pass


def _download(http: DriveHttp, token: str, url: str, cap: int) -> BinaryIO:
    spool = SpooledTemporaryFile(max_size=8 * 1024 * 1024)  # noqa: SIM115 - closed by the caller
    try:
        with closing(http.open_bytes(url, token)) as source:
            size = 0
            while chunk := source.read(1024 * 1024):
                size += len(chunk)
                if size > cap:
                    raise _TooBig
                spool.write(chunk)
    except BaseException:
        spool.close()
        raise
    spool.seek(0)
    return cast(BinaryIO, spool)


class _Drive:
    """Drive calls with one access token, refreshed once when Google says 401."""

    def __init__(self, refresh: Callable[[], Awaitable[str]], token: str) -> None:
        self._refresh, self.token, self._retried = refresh, token, False

    async def call[T](self, fn: Callable[[DriveHttp, str], T], http: DriveHttp) -> T:
        try:
            return await asyncio.to_thread(fn, http, self.token)
        except DriveHttpError as error:
            if error.status != 401 or self._retried:
                raise
        self._retried = True
        self.token = await self._refresh()
        return await asyncio.to_thread(fn, http, self.token)


@dataclass
class _Counts:
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    skipped: int = 0


def make_handler(
    sessions: async_sessionmaker[AsyncSession],
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    data_dir: Path,
    user_id: uuid.UUID,
) -> JobHandler:
    """The job; the access token lives only in this closure's memory."""

    def run(ctx: JobContext) -> None:
        asyncio.run(_sync(ctx, sessions, cipher, config, http, data_dir, user_id))

    return run


async def _sync(
    ctx: JobContext,
    sessions: async_sessionmaker[AsyncSession],
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    data_dir: Path,
    user_id: uuid.UUID,
) -> None:
    async def log(line: str) -> None:
        await asyncio.to_thread(ctx.log, line)

    async with sessions() as session:
        row = await session.get(DriveSync, user_id)
        if row is None or row.target_folder_id is None:
            raise JobFailure("drive_no_folder", "Choose a Drive folder first")
        root_drive, root_app = row.drive_folder_id, row.target_folder_id

        async def token() -> str:
            try:
                return await service.access_token(
                    session, cipher, config, http, user_id
                )
            except DomainError as error:
                raise JobFailure(error.code, error.message) from None

        drive = _Drive(token, await token())
        walker = _Walker(ctx, session, drive, http, data_dir, user_id, log)
        try:
            done = await walker.walk(root_drive, root_app)
        except DriveHttpError:
            raise JobFailure("drive_api_error", "Google Drive did not answer") from None
        if not done:
            return  # cancelled: no last sync time
        c = walker.counts
        await session.execute(
            update(DriveSync)
            .where(DriveSync.user_id == user_id)
            .values(last_sync_at=datetime.now(UTC))
        )
        await session.commit()
        counts = (
            f"{c.created} new, {c.updated} updated, "
            f"{c.unchanged} unchanged, {c.skipped} skipped"
        )
        if walker.stopped:
            await log(f"Stopped at limit ({walker.stopped}): {counts}")
            await asyncio.to_thread(
                ctx.set_progress, 95, f"Stopped at limit ({walker.stopped})"
            )
        else:
            await log(f"Done: {counts}")


class _Walker:
    def __init__(
        self,
        ctx: JobContext,
        session: AsyncSession,
        drive: _Drive,
        http: DriveHttp,
        data_dir: Path,
        user_id: uuid.UUID,
        log: Callable[[str], Awaitable[None]],
    ) -> None:
        self.ctx, self.session, self.drive, self.http = ctx, session, drive, http
        self.data_dir, self.user_id, self.log = data_dir, user_id, log
        self.counts = _Counts()
        self.seen = 0
        self.ticks = 0
        self.folders = 0
        self.bytes = 0
        self.started = time.monotonic()
        self.stopped: str | None = None  # which limit ended the walk early

    async def walk(self, root_drive: str, root_app: uuid.UUID) -> bool:
        """Breadth first; False when the job was cancelled."""
        queue = deque([(root_drive, root_app, 0)])
        while queue:
            drive_id, app_id, depth = queue.popleft()
            page: str | None = None
            while True:
                items, page = await self._list(drive_id, page)
                for item in items:
                    self.ticks += 1
                    # each check opens a database connection: look every 10 items
                    if self.ticks % 10 == 1:
                        if await asyncio.to_thread(self.ctx.is_cancelled):
                            return False
                        if not await service.has_credentials(
                            self.session, self.user_id
                        ):
                            raise JobFailure(
                                "drive_not_connected", "Google Drive was disconnected"
                            )
                    is_folder = item.get("mimeType") == client.FOLDER_MIME
                    self.stopped = self._limit(is_folder)
                    if self.stopped:
                        return True
                    if item.get("mimeType") == client.FOLDER_MIME:
                        child = await self._folder(item, app_id, depth)
                        if child is not None:
                            queue.append((item["id"], child, depth + 1))
                        continue
                    self.seen += 1
                    if self.seen > MAX_FILES:
                        self.stopped = f"{MAX_FILES} files"
                        return True
                    await self._file(item, app_id)
                    if self.seen % 10 == 0:
                        await asyncio.to_thread(
                            self.ctx.set_progress, min(90, self.seen * 90 // MAX_FILES)
                        )
                if not page:
                    break
        return True

    def _limit(self, is_folder: bool) -> str | None:
        """The name of a limit that is reached, else None."""
        if time.monotonic() - self.started >= MAX_SECONDS:
            return f"{MAX_SECONDS // 60} minutes"
        if is_folder and self.folders >= MAX_FOLDERS:
            return f"{MAX_FOLDERS} folders"
        if not is_folder and self.bytes >= MAX_BYTES:
            return f"{MAX_BYTES // (1024 * 1024)} MiB downloaded"
        return None

    async def _list(
        self, drive_id: str, page: str | None
    ) -> tuple[list[dict[str, str]], str | None]:
        return await self.drive.call(
            lambda h, t: client.list_children(h, t, drive_id, page), self.http
        )

    async def _folder(
        self, item: dict[str, str], parent: uuid.UUID, depth: int
    ) -> uuid.UUID | None:
        name = sanitize_name(item.get("name", "")) or "Folder"
        if depth + 1 > MAX_DEPTH:
            self.counts.skipped += 1
            await self.log(f"Skipped folder {name}: deeper than {MAX_DEPTH} levels")
            return None
        mapped = await self.session.get(DriveFile, (self.user_id, item["id"]))
        if mapped is not None:
            return mapped.entry_id
        for n in range(100):
            try:
                entry = await files.create_folder(
                    self.session,
                    self.user_id,
                    self.data_dir,
                    parent,
                    name if n == 0 else f"{name[:90]}-{n}",
                )
                break
            except ConflictError:
                continue
        else:
            return None
        self.folders += 1
        self.session.add(
            DriveFile(user_id=self.user_id, drive_file_id=item["id"], entry_id=entry.id)
        )
        await self.session.commit()
        return entry.id

    async def _skip(self, name: str, why: str) -> None:
        self.counts.skipped += 1
        await self.log(f"Skipped {name}: {why}")

    async def _file(self, item: dict[str, str], parent: uuid.UUID) -> None:
        plan = plan_for(item)
        name = _file_name(item.get("name", ""), plan) if plan else "file"
        if plan is None:
            return await self._skip(name, "type not synced")
        size = item.get("size", "")
        if size.isdigit() and int(size) > plan.cap:
            return await self._skip(name, "too large")
        fingerprint = item.get("md5Checksum") or item.get("modifiedTime")
        mapped = await self.session.get(DriveFile, (self.user_id, item["id"]))
        if mapped is not None and mapped.fingerprint == fingerprint:
            self.counts.unchanged += 1
            return None
        url = client.download_url(item["id"], plan.export_as)
        try:
            spool = await self.drive.call(
                lambda h, t: _download(h, t, url, plan.cap), self.http
            )
        except _TooBig:
            return await self._skip(name, "too large")
        except DriveHttpError as error:
            if error.status not in (403, 404):
                raise
            return await self._skip(name, "Drive refused the download")
        self.bytes += spool.seek(0, 2)
        spool.seek(0)
        try:
            await self._store(
                item, plan, parent, mapped, fingerprint, spool, item.get("name", "")
            )
        except DomainError as error:
            await self._skip(name, error.code)
        finally:
            spool.close()
        return None

    async def _store(
        self,
        item: dict[str, str],
        plan: Plan,
        parent: uuid.UUID,
        mapped: DriveFile | None,
        fingerprint: str | None,
        spool: BinaryIO,
        raw_name: str,
    ) -> None:
        user_id, data_dir, session = self.user_id, self.data_dir, self.session
        if mapped is not None and plan.kind == "md":
            await files.write_md(
                session, user_id, data_dir, mapped.entry_id, _text(spool)
            )
            mapped.fingerprint = fingerprint
            await session.commit()
            self.counts.updated += 1
            return
        if mapped is not None:  # pdf and images have no in-place update
            await files.delete(session, user_id, data_dir, mapped.entry_id)
        for n in range(100):
            name = _file_name(raw_name, plan, n)
            spool.seek(0)
            try:
                entry = await _create(
                    session, user_id, data_dir, parent, plan, name, spool
                )
            except ConflictError:
                continue
            session.add(
                DriveFile(
                    user_id=user_id,
                    drive_file_id=item["id"],
                    entry_id=entry,
                    fingerprint=fingerprint,
                )
            )
            await session.commit()
            self.counts.updated += mapped is not None
            self.counts.created += mapped is None
            return
        raise ConflictError("name_taken", "Could not find a free name")


def _text(stream: BinaryIO) -> str:
    return stream.read().decode("utf-8-sig", errors="replace")


async def _create(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    parent: uuid.UUID,
    plan: Plan,
    name: str,
    spool: BinaryIO,
) -> uuid.UUID:
    if plan.kind == "md":
        entry = await files.create_document(
            session, user_id, data_dir, parent, name, _text(spool)
        )
    elif plan.kind == "pdf":
        entry = await files.save_pdf(session, user_id, data_dir, parent, name, spool)
    else:
        entry = await files.save_image(session, user_id, data_dir, parent, name, spool)
    return entry.id
