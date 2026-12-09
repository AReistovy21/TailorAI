"""Read a Drive folder (an Obsidian vault) into the file list the vault import takes."""

import uuid
from collections import deque
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import TokenCipher
from app.core.errors import UnprocessableError
from app.drive import client, live, service
from app.drive.client import DriveConfig, DriveHttp, DriveHttpError
from app.drive.sync import MAX_DEPTH
from app.files import service as files
from app.files.schemas import VaultSkipped
from app.files.vault import (
    INK_DIR,
    MAX_FILE_BYTES,
    MAX_FILES,
    MAX_INK_BYTES,
    MAX_TOTAL_BYTES,
)

_GOOGLE_PREFIX = "application/vnd.google-apps."


@dataclass
class Collected:
    files: list[tuple[PurePosixPath, bytes]] = field(default_factory=list)
    skipped: list[VaultSkipped] = field(default_factory=list)


def _too_large() -> UnprocessableError:
    return UnprocessableError("file_too_large", "A file or the vault is too big")


class _Reader:
    """Walks one folder tree, breadth first, never above the folder it starts from."""

    def __init__(self, http: DriveHttp, token: str) -> None:
        self.http, self.token = http, token
        self.out = Collected()
        self.total = 0

    def run(self, root: str) -> Collected:
        queue: deque[tuple[str, tuple[str, ...], int]] = deque([(root, (), 0)])
        while queue:
            folder, parts, depth = queue.popleft()
            page: str | None = None
            while True:
                items, page = client.list_children(self.http, self.token, folder, page)
                for item in items:
                    child = self._item(item, parts, depth)
                    if child is not None:
                        queue.append(child)
                if not page:
                    break
        return self.out

    def _skip(self, parts: tuple[str, ...], name: str, reason: str) -> None:
        path = "/".join((*parts, name))
        self.out.skipped.append(VaultSkipped(path=path, reason=reason))

    def _item(
        self, item: dict[str, str], parts: tuple[str, ...], depth: int
    ) -> tuple[str, tuple[str, ...], int] | None:
        name, mime = item.get("name", ""), item.get("mimeType", "")
        if not name or name in (".", "..") or any(c in name for c in "/\\\x00"):
            self._skip(parts, name[:100] or "?", "invalid_name")
        elif mime == client.FOLDER_MIME:
            if name.startswith(".") and (parts or name != INK_DIR):
                self._skip(parts, name, "hidden_folder")
            elif depth + 1 > MAX_DEPTH:
                self._skip(parts, name, "too_deep")
            else:
                return item["id"], (*parts, name), depth + 1
        else:
            self._file(item, parts, name, mime)
        return None

    def _file(
        self, item: dict[str, str], parts: tuple[str, ...], name: str, mime: str
    ) -> None:
        is_ink = parts == (INK_DIR,) and name.lower().endswith(".json")
        in_ink_dir = parts == (INK_DIR,)
        if mime.startswith(_GOOGLE_PREFIX) or not (
            is_ink or (not in_ink_dir and files.supported_kind(name))
        ):
            return self._skip(parts, name, "unsupported_kind")
        if name.startswith("."):
            return self._skip(parts, name, "hidden_file")
        cap = MAX_INK_BYTES if is_ink else MAX_FILE_BYTES
        size = item.get("size", "")
        if size.isdigit() and int(size) > cap:
            raise _too_large()
        if len(self.out.files) >= MAX_FILES:
            raise UnprocessableError("too_many_files", f"At most {MAX_FILES} files")
        try:
            with closing(
                self.http.open_bytes(client.download_url(item["id"], None), self.token)
            ) as source:
                data = source.read(cap + 1)
        except DriveHttpError as error:
            if error.status not in (403, 404):
                raise
            return self._skip(parts, name, "drive_refused")
        self.total += len(data)
        if len(data) > cap or self.total > MAX_TOTAL_BYTES:
            raise _too_large()
        self.out.files.append((PurePosixPath(*parts, name), data))
        return None


async def read_folder(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
    folder_id: str,
) -> Collected:
    """The files of the user's Drive folder, read with the user's own token."""
    fid = live._checked(folder_id)  # noqa: SLF001
    token = await service.access_token(session, cipher, config, http, user_id)
    meta = await live._call(lambda: client.file_meta(http, token, fid))  # noqa: SLF001
    if meta.get("mimeType") != client.FOLDER_MIME:
        raise UnprocessableError("not_a_folder", "That Drive item is not a folder")
    return await live._call(lambda: _Reader(http, token).run(fid))  # noqa: SLF001
