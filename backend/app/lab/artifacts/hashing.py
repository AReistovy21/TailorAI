"""Size and SHA-256 of an artifact: a file, or a folder through a sorted manifest."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import DomainError

_CHUNK = 1024 * 1024


@dataclass(frozen=True)
class ArtifactDigest:
    sha256: str
    size_bytes: int
    is_folder: bool


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _folder_digest(folder: Path) -> ArtifactDigest:
    entries = sorted(folder.rglob("*"), key=lambda p: p.relative_to(folder).as_posix())
    manifest = hashlib.sha256()
    total = 0
    count = 0
    for entry in entries:
        if entry.is_symlink() or not (entry.is_file() or entry.is_dir()):
            raise DomainError(
                "artifact_unsafe", "The artifact folder holds a link or special file."
            )
        if entry.is_dir():
            continue
        size = entry.stat().st_size
        rel = entry.relative_to(folder).as_posix()
        manifest.update(f"{_file_sha256(entry)}  {size}  {rel}\n".encode())
        total += size
        count += 1
    if count == 0:
        raise DomainError("artifact_empty", "The artifact folder has no files.")
    return ArtifactDigest(manifest.hexdigest(), total, True)


def hash_artifact(path: Path) -> ArtifactDigest:
    """A file hashes to its SHA-256; a folder to the SHA-256 of its manifest.

    The manifest has one line `<sha256>  <size>  <path>` per file, sorted by path.
    """
    if path.is_dir():
        return _folder_digest(path)
    return ArtifactDigest(_file_sha256(path), path.stat().st_size, False)
