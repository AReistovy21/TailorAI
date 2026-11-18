"""What a download is, before and after it runs."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DownloadPlan:
    """A request already checked against the Hub: size and hash come from the Hub."""

    model_id: str
    file_name: str
    size_bytes: int
    sha256: str
    destination: Path
    # Re-checked by the worker right before it writes (the path may change meanwhile).
    models_root: Path | None = None


@dataclass(frozen=True)
class DownloadRecord:
    job_id: str
    owner_id: str
    model_id: str
    file_name: str
    size_bytes: int | None
    sha256: str | None
