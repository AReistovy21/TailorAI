"""Browse, read and edit live Drive files with the user's own token."""

import asyncio
import uuid
from collections.abc import Callable
from contextlib import closing
from datetime import datetime
from typing import BinaryIO

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import TokenCipher
from app.core.errors import (
    ConflictError,
    DomainError,
    NotFoundError,
    UnprocessableError,
)
from app.drive import client, service
from app.drive.client import DriveConfig, DriveHttp, DriveHttpError
from app.drive.schemas import (
    DriveBrowsePage,
    DriveEntry,
    DriveFileDetail,
    DrivePathItem,
    DriveSaved,
    DriveText,
)

MAX_TEXT = 2 * 1024 * 1024
MAX_DEPTH = 12
CHUNK = 1024 * 1024
DOC_MIME = "application/vnd.google-apps.document"
# the only types served inline, with their size caps; the Content-Type comes from here
INLINE_TYPES = {
    "application/pdf": 50 * 1024 * 1024,
    "image/png": 10 * 1024 * 1024,
    "image/jpeg": 10 * 1024 * 1024,
    "image/gif": 10 * 1024 * 1024,
    "image/webp": 10 * 1024 * 1024,
}
_EDITABLE_MIMES = frozenset({"text/markdown", "text/plain"})


class ContentTooLarge(Exception):
    """The stream went past its cap: the response is cut, not completed."""


class TooLargeError(DomainError):
    status = 413


class UnsupportedError(DomainError):
    status = 415


DriveApiError = service.DriveApiError


def kind_of(mime: str, name: str) -> str:
    """From the mime type; the extension only decides between text kinds."""
    lower = name.lower()
    if mime == client.FOLDER_MIME:
        return "folder"
    if mime == DOC_MIME:
        return "doc"
    if mime in INLINE_TYPES:
        return "pdf" if mime == "application/pdf" else "image"
    if mime in (
        "text/plain",
        "text/markdown",
        "text/x-markdown",
        "application/octet-stream",
    ):
        if mime in ("text/markdown", "text/x-markdown") or lower.endswith(".md"):
            return "markdown"
        if mime == "text/plain" or lower.endswith(".txt"):
            return "text"
    return "other"


def _time(value: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(value) if value else None
    except ValueError:
        return None


def _entry(meta: dict[str, str], writable: bool) -> DriveEntry:
    mime, name = meta.get("mimeType", ""), meta.get("name", "")
    kind = kind_of(mime, name)
    size = meta.get("size", "")
    return DriveEntry(
        id=meta["id"],
        name=name,
        kind=kind,
        mime_type=mime,
        size=int(size) if size.isdigit() else None,
        modified_time=_time(meta.get("modifiedTime")),
        can_edit=writable and mime in _EDITABLE_MIMES and meta.get("canEdit") == "true",
        web_url=service._safe_web_url(meta.get("webViewLink")),  # noqa: SLF001
    )


async def _call[T](fn: Callable[[], T]) -> T:
    try:
        return await asyncio.to_thread(fn)
    except DriveHttpError as error:
        if error.status == 404:
            raise NotFoundError(
                "drive_file_not_found", "That Drive file was not found"
            ) from None
        raise DriveApiError("drive_api_error", "Google Drive did not answer") from None


async def _token(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
) -> str:
    return await service.access_token(session, cipher, config, http, user_id)


async def browse(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
    parent: str | None,
    page_token: str | None,
) -> DriveBrowsePage:
    parent_id = service._check_id(parent or "root")  # noqa: SLF001
    if page_token is not None and len(page_token) > 2000:
        raise UnprocessableError("invalid_page_token", "The page token is too long")
    token = await _token(session, cipher, config, http, user_id)
    writable = await service.write_access(session, cipher, user_id)
    items, nxt = await _call(
        lambda: client.browse_children(http, token, parent_id, page_token)
    )
    return DriveBrowsePage(
        items=[_entry(i, writable) for i in items], next_page_token=nxt
    )


def _walk(http: DriveHttp, token: str, meta: dict[str, str]) -> list[DrivePathItem]:
    """Ancestors from the root down; stops at a cycle, 12 levels, an unseen parent."""
    path: list[DrivePathItem] = []
    seen = {meta["id"]}
    current = meta.get("parent")
    while current and len(path) < MAX_DEPTH and current not in seen:
        seen.add(current)
        try:
            parent = client.file_meta(http, token, current)
        except (DriveHttpError, ValueError) as error:
            if isinstance(error, DriveHttpError) and error.status not in (0, 403, 404):
                raise
            break
        path.append(DrivePathItem(id=parent["id"], name=parent.get("name", "")))
        current = parent.get("parent")
    return path[::-1]


def _checked(drive_id: str) -> str:
    if drive_id == "root":
        raise UnprocessableError("invalid_drive_id", "That is not a Drive id")
    return service._check_id(drive_id)  # noqa: SLF001


async def detail(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
    drive_id: str,
) -> DriveFileDetail:
    fid = _checked(drive_id)
    token = await _token(session, cipher, config, http, user_id)
    writable = await service.write_access(session, cipher, user_id)
    meta = await _call(lambda: client.file_meta(http, token, fid))
    path = await _call(lambda: _walk(http, token, meta))
    return DriveFileDetail(entry=_entry(meta, writable), path=path)


async def open_content(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
    drive_id: str,
) -> tuple[BinaryIO, str, int]:
    """The open stream of an allow-listed file, its mime type and its cap."""
    fid = _checked(drive_id)
    token = await _token(session, cipher, config, http, user_id)
    meta = await _call(lambda: client.file_meta(http, token, fid))
    mime = meta.get("mimeType", "")
    cap = INLINE_TYPES.get(mime)
    if cap is None:
        raise UnsupportedError(
            "drive_unsupported_type", "This file cannot be shown inline"
        )
    size = meta.get("size", "")
    if size.isdigit() and int(size) > cap:
        raise _too_large()
    url = client.download_url(fid, None)
    return await _call(lambda: http.open_bytes(url, token)), mime, cap


def chunks(stream: BinaryIO, cap: int):  # type: ignore[no-untyped-def]
    """The body in 1 MiB pieces; raises ContentTooLarge past the cap."""
    total = 0
    try:
        while piece := stream.read(CHUNK):
            total += len(piece)
            if total > cap:
                raise ContentTooLarge
            yield piece
    finally:
        stream.close()


def _too_large() -> TooLargeError:
    return TooLargeError("drive_file_too_large", "This file is too large")


def _read_text(http: DriveHttp, token: str, url: str) -> str:
    with closing(http.open_bytes(url, token)) as source:
        data = source.read(MAX_TEXT + 1)
    if len(data) > MAX_TEXT:
        raise _TextTooLarge
    return data.decode("utf-8-sig", errors="replace")


class _TextTooLarge(Exception):
    pass


async def _text_of(http: DriveHttp, token: str, fid: str, export: str | None) -> str:
    url = client.download_url(fid, export)
    try:
        return await _call(lambda: _read_text(http, token, url))
    except _TextTooLarge:
        raise _too_large() from None


async def read_text(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
    drive_id: str,
) -> DriveText:
    fid = _checked(drive_id)
    token = await _token(session, cipher, config, http, user_id)
    writable = await service.write_access(session, cipher, user_id)
    meta = await _call(lambda: client.file_meta(http, token, fid))
    entry = _entry(meta, writable)
    if entry.kind == "doc":
        text = await _text_of(http, token, fid, "text/plain")
        return DriveText(
            text=text, version=meta.get("modifiedTime", ""), kind="doc", can_edit=False
        )
    if entry.kind not in ("markdown", "text"):
        raise UnsupportedError("drive_unsupported_type", "This file is not a text file")
    if entry.size is not None and entry.size > MAX_TEXT:
        raise _too_large()
    text = await _text_of(http, token, fid, None)
    return DriveText(
        text=text,
        version=meta.get("md5Checksum", ""),
        kind=entry.kind,
        can_edit=entry.can_edit,
    )


async def write_text(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
    drive_id: str,
    text: str,
    base_version: str,
) -> DriveSaved:
    fid = _checked(drive_id)
    token = await _token(session, cipher, config, http, user_id)
    not_allowed = ConflictError(
        "drive_edit_not_allowed", "Editing this file is not allowed"
    )
    if not await service.write_access(session, cipher, user_id):
        raise not_allowed
    try:
        data = text.encode("utf-8")
    except UnicodeEncodeError:
        raise UnprocessableError(
            "invalid_text", "The text has characters that cannot be saved"
        ) from None
    if len(data) > MAX_TEXT:
        raise _too_large()
    meta = await _call(lambda: client.file_meta(http, token, fid))
    if meta.get("mimeType") not in _EDITABLE_MIMES:
        raise UnsupportedError(
            "drive_not_editable", "Only .md and .txt files can be edited"
        )
    if meta.get("canEdit") != "true":
        raise not_allowed
    # shortcut: check then write is not atomic (no If-Match for media updates).
    current = meta.get("md5Checksum")
    if not current or current != base_version:
        raise ConflictError("drive_file_changed", "The file changed on Drive")
    try:
        md5, modified = await asyncio.to_thread(
            client.upload_text, http, token, fid, data, str(meta.get("mimeType"))
        )
    except DriveHttpError as error:
        if error.status == 403:
            raise not_allowed from None
        if error.status == 404:
            raise NotFoundError(
                "drive_file_not_found", "That Drive file was not found"
            ) from None
        raise DriveApiError("drive_api_error", "Google Drive did not answer") from None
    if not md5:
        raise DriveApiError("drive_api_error", "Google Drive did not answer")
    return DriveSaved(version=md5, modified_time=_time(modified))
