"""Name validation and safe path resolution under one user's root directory."""

import re
from pathlib import Path

from app.core.errors import UnprocessableError

MAX_NAME = 100
_BAD_CHARS = re.compile(r'[\x00-\x1f<>:"/\\|?*]')
_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)


def _bad(message: str) -> UnprocessableError:
    return UnprocessableError("invalid_name", message)


def validate_name(name: str) -> str:
    """One path segment: no separators, no dots tricks, no Windows reserved names."""
    if not name or not name.strip():
        raise _bad("Name is empty")
    if len(name) > MAX_NAME:
        raise _bad(f"Name is longer than {MAX_NAME} characters")
    if _BAD_CHARS.search(name):
        raise _bad("Name has a forbidden character")
    if name.startswith(".") or name.endswith((".", " ")) or name[0] == " ":
        raise _bad("Name cannot start with a dot or end with a dot or space")
    if name.split(".")[0].strip().upper() in _RESERVED:
        raise _bad("Name is reserved by the operating system")
    return name


def safe_path(root: Path, rel_path: str) -> Path:
    """The real path of `rel_path` under `root`; refuses escapes and symlinks."""
    base = root.resolve()
    current = base
    for part in rel_path.split("/"):
        current = current / validate_name(part)
        if current.is_symlink():
            raise UnprocessableError("invalid_path", "Symlinks are not allowed")
    if not current.resolve().is_relative_to(base):
        raise UnprocessableError("invalid_path", "Path is outside the user's folder")
    return current
