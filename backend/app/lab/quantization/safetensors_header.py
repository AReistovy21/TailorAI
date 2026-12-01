"""Read the JSON header of a safetensors file, never its tensors."""

import json
from pathlib import Path

_MAX_HEADER = 100 * 1024 * 1024  # a bad file must not make us allocate gigabytes


def is_regular_file(path: Path) -> bool:
    """A real file: not a link (even a broken one), a folder or a device."""
    return not path.is_symlink() and path.is_file()


def tensor_headers(path: Path) -> dict[str, object]:
    """Tensor name to header entry; `ValueError` on a link or a malformed header."""
    if not is_regular_file(path):
        raise ValueError("not a regular file")
    with path.open("rb") as f:
        size = int.from_bytes(f.read(8), "little")
        if not 0 < size <= _MAX_HEADER:
            raise ValueError("bad safetensors header size")
        raw = f.read(size)
    if len(raw) != size:
        raise ValueError("truncated safetensors header")
    header = json.loads(raw)
    if not isinstance(header, dict):
        raise ValueError("safetensors header is not an object")
    header.pop("__metadata__", None)
    return header
