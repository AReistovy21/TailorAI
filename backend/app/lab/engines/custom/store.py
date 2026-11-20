"""Custom engines the user registered, kept in the data directory."""

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

_FILE_NAME = "custom_engines.json"


class CustomEngineStoreError(Exception):
    """The file cannot be read or written."""


@dataclass(frozen=True)
class CustomEngineRecord:
    name: str
    version: str
    directory: str
    entry: str
    entry_sha256: str
    declaration: dict[str, object]


class CustomEngineStore:
    # shortcut: whole file rewritten on each add; upgrade to a Lab table in P2
    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / _FILE_NAME

    def all(self) -> list[CustomEngineRecord]:
        if not self._path.exists():
            return []
        try:
            items = json.loads(self._path.read_text(encoding="utf-8"))["engines"]
            return [
                CustomEngineRecord(
                    i["name"],
                    i["version"],
                    i["directory"],
                    i["entry"],
                    i["entrySha256"],
                    i["declaration"],
                )
                for i in items
            ]
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise CustomEngineStoreError("custom engine file is unreadable") from error

    def add(self, record: CustomEngineRecord) -> None:
        records = [*self.all(), record]
        body = {
            "engines": [
                {
                    "name": r.name,
                    "version": r.version,
                    "directory": r.directory,
                    "entry": r.entry,
                    "entrySha256": r.entry_sha256,
                    "declaration": r.declaration,
                }
                for r in records
            ]
        }
        tmp_name = ""
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=self._path.parent,
                delete=False,
                suffix=".tmp",
            ) as tmp:
                tmp_name = tmp.name
                json.dump(body, tmp)
            os.replace(tmp_name, self._path)
        except OSError as error:
            if tmp_name:
                Path(tmp_name).unlink(missing_ok=True)
            raise CustomEngineStoreError(
                "custom engine file cannot be written"
            ) from error
