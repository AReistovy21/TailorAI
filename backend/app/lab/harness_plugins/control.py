"""Host side of a project's `control/` folder: validate, write and delete.

Only four path shapes are managed. Writes validate with the P12.2a rules first,
refuse links and replace the file atomically.
"""

import os
import re
import tempfile
from pathlib import Path

from app.lab.harness_projects.folders import MAX_PATH_LENGTH, _stays_inside
from app.lab.plugins.markdown_files import FileKind, scan_control

_NAME = r"[a-z0-9-]{1,64}"
_STEM = r"[a-z0-9][a-z0-9._-]{0,99}"
_SHAPES: tuple[tuple[re.Pattern[str], FileKind], ...] = (
    (re.compile(r"AGENTS\.md"), "agents"),
    (re.compile(rf"skills/{_NAME}/SKILL\.md"), "skill"),
    (re.compile(rf"prompts/{_STEM}\.md"), "prompt"),
    (re.compile(rf"nodes/{_STEM}\.md"), "node"),
)


class ControlPathError(ValueError):
    """The path is not one of the managed shapes, or goes through a link."""


class ControlContentError(ValueError):
    """The content failed the P12.2a rules; the message never echoes it."""


def kind_of(path: str) -> FileKind | None:
    """The kind of a managed path, None for anything else."""
    if len(path) > MAX_PATH_LENGTH:
        return None
    for shape, kind in _SHAPES:
        if shape.fullmatch(path):
            return kind
    return None


def _target(control: Path, path: str) -> Path:
    if kind_of(path) is None:
        raise ControlPathError("path is not a managed control file")
    target = control.joinpath(*path.split("/"))
    if not _stays_inside(control, target) or (target.exists() and not target.is_file()):
        raise ControlPathError("path goes through a link")
    return target


def _validate(path: str, data: bytes) -> None:
    """Run the P12.2a scan on a scratch copy; nothing touches the project."""
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        copy = root.joinpath(*path.split("/"))
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(data)
        scan = scan_control(root)
        if scan.errors:
            raise ControlContentError(scan.errors[0].message)


def _replace(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=target.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(temp, target)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def write_file(control: Path, path: str, content: str) -> None:
    """Validate and atomically write one managed `.md` file."""
    target = _target(control, path)
    data = content.encode()
    _validate(path, data)
    _replace(target, data)


def delete_file(control: Path, path: str) -> bool:
    """Delete one managed file; False when it is not there."""
    target = _target(control, path)
    if not target.is_file():
        return False
    target.unlink()
    return True


def write_hooks(control: Path, data: bytes) -> None:
    """Atomically write `hooks.json` (already validated by the caller)."""
    target = control / "hooks.json"
    if not _stays_inside(control, target) or (target.exists() and not target.is_file()):
        raise ControlPathError("hooks.json goes through a link")
    _replace(target, data)
