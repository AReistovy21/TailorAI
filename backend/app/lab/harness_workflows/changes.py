"""Snapshot of a project's `work/` at run start, and the diff against it (P12.6)."""

import difflib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.lab.harness_projects import folders

MAX_FILES = 200
MAX_FILE_BYTES = 200 * 1024
MAX_DIFF_CHARS = 100_000
MAX_CHANGES = 200


@dataclass(frozen=True)
class Change:
    path: str
    status: Literal["added", "modified", "removed"]
    diff: str


def _read(work: Path, relative: str) -> str | None:
    """The file's text, or None when it is binary, too big, a link or unreadable."""
    try:
        path = folders.safe_file(work, relative)
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        text, _, truncated = folders.read_text(work, path)
    except (OSError, ValueError):  # UnsafePathError and NotTextError are ValueErrors
        return None
    return None if truncated else text


def _scan(work: Path, limit: int) -> dict[str, str]:
    files: dict[str, str] = {}
    entries, _ = folders.list_files(work)
    for relative, is_dir, _size in sorted(entries):
        if is_dir:
            continue
        text = _read(work, relative)
        if text is None:
            continue
        files[relative] = text
        if len(files) == limit:
            break
    return files


def take_snapshot(work: Path, dest: Path) -> None:
    dest.write_text(json.dumps(_scan(work, MAX_FILES)), encoding="utf-8")


def load_snapshot(path: Path) -> dict[str, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _diff(path: str, old: str, new: str) -> str:
    lines = difflib.unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        f"a/{path}",
        f"b/{path}",
    )
    text = "".join(lines)
    if len(text) > MAX_DIFF_CHARS:
        return text[:MAX_DIFF_CHARS] + "\n... (diff cut)\n"
    return text


def compute(work: Path, snapshot: Path) -> list[Change]:
    """Files that differ now from the snapshot; empty when there is no snapshot."""
    if not snapshot.is_file():
        return []
    before = load_snapshot(snapshot)
    # same scan limits as the snapshot, so an untouched file never looks removed
    now = _scan(work, MAX_FILES * 2)
    result: list[Change] = []
    for path in sorted(before.keys() | now.keys()):
        old, new = before.get(path), now.get(path)
        if old == new:
            continue
        if old is None:
            result.append(Change(path, "added", _diff(path, "", str(new))))
        elif new is None:
            if (work / path).exists():
                continue  # now binary, too big or a link: not a removal
            result.append(Change(path, "removed", _diff(path, old, "")))
        else:
            result.append(Change(path, "modified", _diff(path, old, new)))
    return result[:MAX_CHANGES]
