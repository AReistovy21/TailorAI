"""What a download is, before and after it runs."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

type DownloadKind = Literal["file", "folder"]


@dataclass(frozen=True)
class DownloadPlan:
    """A request already checked against the Hub: size and hash come from the Hub."""

    model_id: str
    file_name: str
    size_bytes: int
    # The Hub's SHA-256 (LFS files); None for a small git file, checked by `git_sha1`.
    sha256: str | None
    destination: Path
    # Re-checked by the worker right before it writes (the path may change meanwhile).
    models_root: Path | None = None
    # The Hub's `blobId` of a file kept in git, not LFS: the Hub has no SHA-256 for it.
    git_sha1: str | None = None


@dataclass(frozen=True)
class FolderPlan:
    """Every file of a model folder, each already checked against the Hub."""

    model_id: str
    files: tuple[DownloadPlan, ...]
    models_root: Path

    @property
    def size_bytes(self) -> int:
        return sum(file.size_bytes for file in self.files)


@dataclass(frozen=True)
class DownloadRecord:
    job_id: str
    owner_id: str
    model_id: str
    # Empty for a folder.
    file_name: str
    size_bytes: int | None
    # For a folder: SHA-256 of its manifest (`<sha256>  <name>` lines, sorted).
    sha256: str | None
    # Records written before P1.21 have no kind: they are files.
    kind: DownloadKind = "file"
