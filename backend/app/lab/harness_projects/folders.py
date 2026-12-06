"""The two folders of a project, named by its id; reads never leave them.

`work/` is mounted in the sandbox container; `control/` never is (D13).
"""

import codecs
import os
import shutil
import stat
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
    """Remove both folders; a missing one is fine, any other failure raises OSError."""
    base = project_dir(data_dir, project_id)
    if not base.exists() and not _is_link(base):
        return
    # rmtree removes a symlink itself and never follows it.
    shutil.rmtree(base)


def _is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def _stays_inside(root: Path, path: Path) -> bool:
    """No link from `root` down to `path`, and the real path is inside `root`."""
    if _is_link(root):
        return False
    current = root
    for part in path.relative_to(root).parts:
        current = current / part
        if _is_link(current):
            return False
    return path.resolve().is_relative_to(root.resolve())


def list_files(root: Path) -> tuple[list[tuple[str, bool, int]], bool]:
    """Recursive `(relative path, is_dir, size)`, at most MAX_ENTRIES, links skipped."""
    items: list[tuple[str, bool, int]] = []
    if not root.is_dir() or _is_link(root):
        return items, False
    pending = [root]
    while pending:
        folder = pending.pop()
        for entry in sorted(folder.iterdir()):
            try:
                if not _stays_inside(root, entry):
                    continue
                is_dir = entry.is_dir()
                size = 0 if is_dir else entry.stat().st_size
            except OSError:
                continue
            if len(items) == MAX_ENTRIES:
                return items, True
            items.append((entry.relative_to(root).as_posix(), is_dir, size))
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
    current = root.joinpath(*parts)
    if not _stays_inside(root, current) or not current.is_file():
        raise UnsafePathError("unsafe path")
    return current


def read_text(root: Path, path: Path) -> tuple[str, int, bool]:
    """`(text, size, truncated)`; NotTextError for binary content.

    Opens first, then checks the open handle, so a swap after safe_file is caught.
    """
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise UnsafePathError("unsafe path")
        proc = Path(f"/proc/self/fd/{fd}")
        # shortcut: off Linux the handle path is not read, only re-checked by path;
        # upgrade with GetFinalPathNameByHandle.
        real = Path(os.readlink(proc)) if proc.exists() else path.resolve()
        if not _stays_inside(root, path) or not real.is_relative_to(root.resolve()):
            raise UnsafePathError("unsafe path")
        handle = os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise
    with handle:
        raw = handle.read(MAX_CONTENT_BYTES)
    size = info.st_size
    if b"\0" in raw:
        raise NotTextError
    try:
        # final=False tolerates a multibyte character cut by the size limit.
        text = codecs.getincrementaldecoder("utf-8")().decode(raw, final=False)
    except UnicodeDecodeError as error:
        raise NotTextError from error
    return text, size, size > MAX_CONTENT_BYTES
