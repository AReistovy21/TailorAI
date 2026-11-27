"""Calibration datasets: text files in `<data dir>/datasets`, chosen by name."""

import hashlib
from pathlib import Path

from app.core.errors import NotFoundError
from app.lab.downloads.paths import UnsafePathError, _checked_parts


def resolve_dataset_file(data_dir: Path, name: str) -> Path:
    """`<data dir>/datasets/<name>.txt`, never outside the datasets folder.

    Raises `NotFoundError("dataset_not_found", ...)` when the file does not exist and
    also when `name` is unsafe (same error, so a name cannot be probed).
    """
    missing = NotFoundError("dataset_not_found", "The dataset does not exist.")
    try:
        parts = _checked_parts(name, "dataset name", min_parts=1)
    except UnsafePathError:
        raise missing from None
    root = (data_dir / "datasets").resolve()
    path = (root / f"{name}.txt").resolve()  # follows symlinks
    if len(parts) != 1 or path.parent != root or not path.is_file():
        raise missing
    return path


def dataset_hash(path: Path) -> str:
    """SHA-256 hex digest of the file content, read in chunks."""
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def copy_hashing(source: Path, target: Path) -> str:
    """Copy `source` to `target` in one chunked pass; SHA-256 of what was copied."""
    digest = hashlib.sha256()
    with source.open("rb") as src, target.open("wb") as dst:
        while chunk := src.read(1024 * 1024):
            digest.update(chunk)
            dst.write(chunk)
    return digest.hexdigest()
