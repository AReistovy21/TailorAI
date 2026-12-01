"""Size and SHA-256 of an artifact: a file, or a folder through a sorted manifest."""

import hashlib
import json
import os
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


def _unsafe() -> DomainError:
    return DomainError(
        "artifact_unsafe", "The artifact folder holds a link, special file or odd name."
    )


def _entries(folder: Path) -> list[Path]:
    """Every file under `folder`, sorted; a link, junction or odd name raises."""
    files: list[Path] = []
    for root, dirs, names in os.walk(folder, followlinks=False):
        for name in (*dirs, *names):
            entry = Path(root, name)
            if entry.is_symlink() or entry.is_junction():
                raise _unsafe()
            if any(ord(c) < 32 for c in name):
                raise _unsafe()
        for name in names:
            entry = Path(root, name)
            if not entry.is_file():
                raise _unsafe()
            files.append(entry)
    return sorted(files, key=lambda p: p.relative_to(folder).as_posix())


def _folder_digest(folder: Path) -> ArtifactDigest:
    manifest = hashlib.sha256()
    total = 0
    files = _entries(folder)
    if not files:
        raise DomainError("artifact_empty", "The artifact folder has no files.")
    for entry in files:
        size = entry.stat().st_size
        rel = entry.relative_to(folder).as_posix()
        # JSON per line: a name can never be read as another field or line.
        manifest.update(json.dumps([_file_sha256(entry), size, rel]).encode() + b"\n")
        total += size
    return ArtifactDigest(manifest.hexdigest(), total, True)


def hash_artifact(path: Path) -> ArtifactDigest:
    """A file hashes to its SHA-256; a folder to the SHA-256 of its manifest.

    The manifest has one JSON line `[sha256, size, path]` per file, sorted by path.
    """
    if path.is_symlink() or path.is_junction():
        raise _unsafe()
    if path.is_dir():
        return _folder_digest(path)
    if not path.is_file():
        raise _unsafe()
    return ArtifactDigest(_file_sha256(path), path.stat().st_size, False)
