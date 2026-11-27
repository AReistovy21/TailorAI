"""Cache of importance matrices: one per (model, dataset content, model weights)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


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

    Hashes, in sorted file-name order, each weight file's name and size, plus the
    safetensors header (never the weights). Never raises for an odd folder.
    """
    raise NotImplementedError("P2.6b")


class DbImatrixCache:
    """`ImatrixCache` on the Lab database and `<data dir>/imatrix`."""

    def __init__(self, maker: async_sessionmaker[AsyncSession], data_dir: Path) -> None:
        raise NotImplementedError("P2.6b")

    def get(self, key: ImatrixKey) -> Path | None:
        raise NotImplementedError("P2.6b")

    def put(self, key: ImatrixKey, path: Path) -> None:
        raise NotImplementedError("P2.6b")
