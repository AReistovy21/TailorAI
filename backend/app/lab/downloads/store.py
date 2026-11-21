"""Result records of downloads: one JSON file per job in `<data dir>/downloads`."""

import json
import os
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

from app.lab.downloads.domain import DownloadRecord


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
        for path in self._dir.glob("*.json"):
            yield DownloadRecord(**json.loads(path.read_text(encoding="utf-8")))
