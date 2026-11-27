"""Cache of importance matrices: one per (model, dataset content, model weights)."""

import asyncio
import contextlib
import hashlib
import os
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, TypeVar

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.lab.quantization.datasets import copy_hashing
from app.lab.quantization.models import ImatrixEntry

_WEIGHT_SUFFIXES = (".safetensors", ".bin", ".gguf", ".pt", ".pth")
_MAX_HEADER = 100 * 1024 * 1024  # same cap as gguf/plugin.py
_FOLDER = "imatrix"

T = TypeVar("T")


@dataclass(frozen=True)
class ImatrixKey:
    """What an importance matrix depends on; it does not depend on the format."""

    source_model: str
    dataset_hash: str
    source_fingerprint: str


class ImatrixCache(Protocol):
    """Blocking cache used by a quantizer plugin, which runs in a worker thread."""

    def get(self, key: ImatrixKey) -> Path | None:
        """A file that is safe to read, or None; a cached file never changes."""
        ...

    def put(self, key: ImatrixKey, path: Path) -> None:
        """Keep a copy of `path`; the caller may delete its own file afterwards."""
        ...


def source_fingerprint(folder: Path) -> str:
    """SHA-256 hex digest that changes when the model weights in `folder` change.

    Hashes, in sorted file-name order, each weight file's name, size and mtime, plus
    the safetensors header (never the weights). Never raises for an odd folder.
    """
    digest = hashlib.sha256()
    try:
        files = sorted(
            (f.relative_to(folder).as_posix(), f)
            for f in folder.rglob("*")
            if f.suffix in _WEIGHT_SUFFIXES and f.is_file()
        )
    except OSError:
        files = []
    for name, path in files:
        with contextlib.suppress(OSError):
            info = path.stat()  # mtime too: a rewrite changes the key, a copy misses
            digest.update(f"{name}\0{info.st_size}\0{info.st_mtime_ns}\0".encode())
            if path.suffix == ".safetensors":
                digest.update(_safetensors_header(path))
    return digest.hexdigest()


def _safetensors_header(path: Path) -> bytes:
    with path.open("rb") as f:
        prefix = f.read(8)
        size = int.from_bytes(prefix, "little")
        if not 0 < size <= _MAX_HEADER:
            return prefix  # broken header: hash what was read
        return prefix + f.read(size)


def _file_sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _remove(path: Path) -> None:
    with contextlib.suppress(OSError):
        path.unlink(missing_ok=True)


# shortcut: no eviction and no size limit on <data dir>/imatrix; add them when
# the cache grows enough to matter (one file per model and dataset).
class DbImatrixCache:
    """`ImatrixCache` on the Lab database and `<data dir>/imatrix`."""

    def __init__(self, maker: async_sessionmaker[AsyncSession], data_dir: Path) -> None:
        self._maker = maker
        self._data_dir = data_dir
        self._folder = data_dir / _FOLDER

    def get(self, key: ImatrixKey) -> Path | None:
        row = self._run(lambda s: self._find(s, key))
        if row is None:
            return None
        path: Path | None = None
        root = self._folder
        if "\0" not in row.path:  # resolve() does not reject NUL on every OS
            with contextlib.suppress(OSError, ValueError):
                root = self._folder.resolve()
                path = (self._data_dir / row.path).resolve()
        if path is None or path.parent != root:  # never read or delete outside
            self._run(lambda s: self._delete(s, row.id))
            return None
        try:
            valid = path.stat().st_size == row.size_bytes and (
                _file_sha256(path) == row.sha256
            )
        except OSError:
            valid = False
        if not valid:
            self._run(lambda s: self._delete(s, row.id))
            if not self._run(lambda s: self._referenced(s, row.path)):
                _remove(path)
            return None
        return path

    def put(self, key: ImatrixKey, path: Path) -> None:
        if self.get(key) is not None:  # keep the first one
            return
        self._folder.mkdir(parents=True, exist_ok=True)
        temp = self._folder / f".{uuid.uuid4().hex}.tmp"
        try:
            sha = copy_hashing(path, temp)
            final = self._folder / f"{sha}.dat"
            # same content already there (another job may hold it open on Windows)
            if not (final.is_file() and _file_sha256(final) == sha):
                os.replace(temp, final)
        finally:
            _remove(temp)
        entry = ImatrixEntry(
            source_model=key.source_model,
            dataset_hash=key.dataset_hash,
            source_fingerprint=key.source_fingerprint,
            path=f"{_FOLDER}/{sha}.dat",
            size_bytes=final.stat().st_size,
            sha256=sha,
        )
        if not self._run(lambda s: self._insert(s, entry)):
            # another run stored this key first: drop our file unless a row uses it
            if not self._run(lambda s: self._referenced(s, entry.path)):
                _remove(final)

    def _run(self, work: Callable[[AsyncSession], Awaitable[T]]) -> T:
        async def run() -> T:
            async with self._maker() as session:
                return await work(session)

        return asyncio.run(run())

    @staticmethod
    async def _find(session: AsyncSession, key: ImatrixKey) -> ImatrixEntry | None:
        return await session.scalar(
            select(ImatrixEntry).where(
                ImatrixEntry.source_model == key.source_model,
                ImatrixEntry.dataset_hash == key.dataset_hash,
                ImatrixEntry.source_fingerprint == key.source_fingerprint,
            )
        )

    @staticmethod
    async def _delete(session: AsyncSession, entry_id: uuid.UUID) -> None:
        await session.execute(delete(ImatrixEntry).where(ImatrixEntry.id == entry_id))
        await session.commit()

    @staticmethod
    async def _insert(session: AsyncSession, entry: ImatrixEntry) -> bool:
        session.add(entry)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            return False
        return True

    @staticmethod
    async def _referenced(session: AsyncSession, path: str) -> bool:
        found = await session.scalar(
            select(ImatrixEntry.id).where(ImatrixEntry.path == path).limit(1)
        )
        return found is not None
