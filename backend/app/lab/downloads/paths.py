"""Where a downloaded file may be written: only under `<data dir>/models`."""

from pathlib import Path, PurePosixPath


class UnsafePathError(ValueError):
    """The model id or file name would place the file outside the models folder."""


_FORBIDDEN = ("\\", "\0", ":")


def _checked_parts(value: str, label: str, *, min_parts: int) -> tuple[str, ...]:
    if not value or any(ch in value for ch in _FORBIDDEN) or value.startswith("/"):
        raise UnsafePathError(f"unsafe {label}")
    parts = PurePosixPath(value).parts
    if len(parts) < min_parts or "/".join(parts) != value:  # catches `a//b` and `./a`
        raise UnsafePathError(f"unsafe {label}")
    if any(part in (".", "..") for part in parts):
        raise UnsafePathError(f"unsafe {label}")
    return parts


def safe_folder(models_root: Path, model_id: str) -> Path:
    """`<root>/<org>/<name>`, never outside `models_root` (symlinks included)."""
    id_parts = _checked_parts(model_id, "model id", min_parts=2)
    if len(id_parts) != 2:
        raise UnsafePathError("unsafe model id")
    return _inside(models_root, models_root.joinpath(*id_parts))


def safe_destination(models_root: Path, model_id: str, file_name: str) -> Path:
    """`<root>/<org>/<name>/<file>`, never outside `models_root` (symlinks included)."""
    folder = safe_folder(models_root, model_id)
    file_parts = _checked_parts(file_name, "file name", min_parts=1)
    return _inside(models_root, folder.joinpath(*file_parts))


def _inside(models_root: Path, path: Path) -> Path:
    root = models_root.resolve()
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        raise UnsafePathError("path leaves the models folder")
    return resolved
