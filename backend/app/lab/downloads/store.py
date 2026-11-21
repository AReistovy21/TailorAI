"""Result records of downloads: one JSON file per job in `<data dir>/downloads`.

It also keeps the install markers of model folders: a folder whose files are being
moved into place, or whose last install failed half way, has a marker.
"""

import hashlib
import json
import logging
import os
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

from app.lab.downloads.domain import DownloadRecord

logger = logging.getLogger(__name__)


class DownloadStore:
    def __init__(self, data_dir: Path) -> None:
        self._dir = data_dir / "downloads"

    def write(self, record: DownloadRecord) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        target = self._dir / f"{record.job_id}.json"
        temp = target.with_suffix(".tmp")
        temp.write_text(json.dumps(record.__dict__), encoding="utf-8")
        os.replace(temp, target)

    def read(self, job_id: UUID) -> DownloadRecord | None:
        path = self._dir / f"{job_id}.json"
        if not path.is_file():
            return None
        return DownloadRecord(**json.loads(path.read_text(encoding="utf-8")))

    def records(self) -> Iterator[DownloadRecord]:
        """Every readable record; a corrupt one is skipped, not fatal for the rest."""
        for path in sorted(self._dir.glob("*.json")):  # stable order, any OS
            try:
                yield DownloadRecord(**json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError, TypeError):
                logger.warning("Skipped an unreadable download record")

    def mark_installing(self, model_id: str) -> None:
        marker = self._marker(model_id)
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()

    def clear_installing(self, model_id: str) -> None:
        self._marker(model_id).unlink(missing_ok=True)

    def is_installing(self, model_id: str) -> bool:
        return self._marker(model_id).exists()

    def _marker(self, model_id: str) -> Path:
        # A hash: the model id never becomes a path, and `a/b` cannot meet `a_b`.
        name = hashlib.sha256(model_id.encode()).hexdigest()
        return self._dir / "installing" / name
