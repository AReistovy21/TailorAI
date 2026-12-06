"""The two folders of a project, named by its id; reads never leave them.

`work/` is mounted in the sandbox container; `control/` never is (D13).
"""

import codecs
import shutil
from pathlib import Path
from uuid import UUID

from app.lab.downloads.paths import UnsafePathError

MAX_ENTRIES = 1000
MAX_CONTENT_BYTES = 256 * 1024
MAX_PATH_LENGTH = 512


class NotTextError(ValueError):
    """The file is binary."""


def project_dir(data_dir: Path, project_id: UUID) -> Path:
    return data_dir / "harness-projects" / str(project_id)


def area_dir(data_dir: Path, project_id: UUID, area: str) -> Path:
    return project_dir(data_dir, project_id) / area


def create_folders(data_dir: Path, project_id: UUID) -> None:
    base = project_dir(data_dir, project_id)
    (base / "work").mkdir(parents=True)
    (base / "control").mkdir()


def remove_folders(data_dir: Path, project_id: UUID) -> None:
    # rmtree removes a symlink itself and never follows it.
    shutil.rmtree(project_dir(data_dir, project_id), ignore_errors=True)


def _is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def list_files(root: Path) -> tuple[list[tuple[str, bool, int]], bool]:
    """Recursive `(relative path, is_dir, size)`, at most MAX_ENTRIES, links skipped."""
    items: list[tuple[str, bool, int]] = []
    if not root.is_dir() or _is_link(root):
        return items, False
    pending = [root]
    while pending:
        folder = pending.pop()
        for entry in sorted(folder.iterdir()):
            if _is_link(entry):
                continue
            is_dir = entry.is_dir()
            if len(items) == MAX_ENTRIES:
                return items, True
            items.append(
                (
                    entry.relative_to(root).as_posix(),
                    is_dir,
                    0 if is_dir else entry.stat().st_size,
                )
            )
            if is_dir:
                pending.append(entry)
    return items, False


def safe_file(root: Path, relative: str) -> Path:
    """The regular file `relative` inside `root`, or UnsafePathError."""
    if not relative or len(relative) > MAX_PATH_LENGTH:
        raise UnsafePathError("unsafe path")
    if any(ch in relative for ch in ("\\", "\0", ":")) or relative.startswith("/"):
        raise UnsafePathError("unsafe path")
    parts = relative.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise UnsafePathError("unsafe path")
    current = root
    if _is_link(current):
        raise UnsafePathError("unsafe path")
    for part in parts:
        current = current / part
        if _is_link(current):
            raise UnsafePathError("unsafe path")
    if not current.is_file() or not current.resolve().is_relative_to(root.resolve()):
        raise UnsafePathError("unsafe path")
    return current


def read_text(path: Path) -> tuple[str, int, bool]:
    """`(text, size, truncated)`; NotTextError for binary content."""
    size = path.stat().st_size
    with path.open("rb") as handle:
        raw = handle.read(MAX_CONTENT_BYTES)
    if b"\0" in raw:
        raise NotTextError
    try:
        # final=False tolerates a multibyte character cut by the size limit.
        text = codecs.getincrementaldecoder("utf-8")().decode(raw, final=False)
    except UnicodeDecodeError as error:
        raise NotTextError from error
    return text, size, size > MAX_CONTENT_BYTES
