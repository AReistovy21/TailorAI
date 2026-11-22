"""Unpack a downloaded engine without letting it write outside the target."""

import shutil
import stat
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

from app.lab.engines.manager.errors import UnsafeArchiveError

MAX_TOTAL_BYTES = 8 * 1024**3
MAX_FILES = 20_000
_COPY_CHUNK = 1024 * 1024


def _inside(target: Path, name: str) -> Path:
    """The destination of a member, or UnsafeArchiveError when it leaves `target`."""
    posix = PurePosixPath(name.replace("\\", "/"))
    if posix.is_absolute() or ".." in posix.parts or ":" in name:
        raise UnsafeArchiveError
    destination = (target / Path(*posix.parts)).resolve()
    if not destination.is_relative_to(target.resolve()):
        raise UnsafeArchiveError
    return destination


def _zip(archive: Path, target: Path, max_bytes: int, max_files: int) -> None:
    with zipfile.ZipFile(archive) as zf:
        members = zf.infolist()
        if len(members) > max_files:
            raise UnsafeArchiveError
        total = 0
        for member in members:
            mode = member.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise UnsafeArchiveError
            total += member.file_size
            if total > max_bytes:
                raise UnsafeArchiveError
            _inside(target, member.filename)  # check every name before writing any
        for member in members:
            destination = _inside(target, member.filename)
            if member.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member) as source, destination.open("wb") as out:
                shutil.copyfileobj(source, out, _COPY_CHUNK)


def _tar(archive: Path, target: Path, max_bytes: int, max_files: int) -> None:
    with tarfile.open(archive, "r:*") as tf:
        members = tf.getmembers()
        if len(members) > max_files:
            raise UnsafeArchiveError
        total = 0
        for member in members:
            if (
                member.issym()
                or member.islnk()
                or not (member.isfile() or member.isdir())
            ):
                raise UnsafeArchiveError
            total += member.size
            if total > max_bytes:
                raise UnsafeArchiveError
            _inside(target, member.name)
        for member in members:
            destination = _inside(target, member.name)
            if member.isdir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            source = tf.extractfile(member)
            if source is None:
                raise UnsafeArchiveError
            with source, destination.open("wb") as out:
                shutil.copyfileobj(source, out, _COPY_CHUNK)


def safe_extract(
    archive: Path,
    target: Path,
    *,
    max_bytes: int = MAX_TOTAL_BYTES,
    max_files: int = MAX_FILES,
) -> None:
    """Extract a .zip, .tar.gz or .tgz; every member is checked first."""
    target.mkdir(parents=True, exist_ok=True)
    name = archive.name.lower()
    try:
        if name.endswith(".zip"):
            _zip(archive, target, max_bytes, max_files)
        elif name.endswith((".tar.gz", ".tgz")):
            _tar(archive, target, max_bytes, max_files)
        else:
            raise UnsafeArchiveError
    except (zipfile.BadZipFile, tarfile.TarError, OSError):
        raise UnsafeArchiveError from None
