"""Calibration datasets: text files in `<data dir>/datasets`, chosen by name."""

from pathlib import Path


def resolve_dataset_file(data_dir: Path, name: str) -> Path:
    """`<data dir>/datasets/<name>.txt`, never outside the datasets folder.

    Raises `NotFoundError("dataset_not_found", ...)` when the file does not exist and
    also when `name` is unsafe (same error, so a name cannot be probed).
    """
    raise NotImplementedError("P2.6b")


def dataset_hash(path: Path) -> str:
    """SHA-256 hex digest of the file content, read in chunks."""
    raise NotImplementedError("P2.6b")
