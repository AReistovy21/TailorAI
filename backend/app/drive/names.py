"""Turn a Drive file name into a name the Files feature accepts."""

import re
from pathlib import Path

from app.core.errors import UnprocessableError
from app.files.paths import MAX_NAME, validate_name

_BAD = re.compile(r'[\x00-\x1f<>:"/\\|?*]')


def sanitize_name(raw: str) -> str | None:
    """A valid one-segment name from `raw`, or None when nothing usable is left."""
    name = _BAD.sub("_", raw).strip(". ")
    if not name:
        return None
    if len(name) > MAX_NAME:
        suffix = Path(name).suffix
        suffix = suffix if len(suffix) <= 10 else ""
        name = (name[: MAX_NAME - len(suffix)] + suffix).strip(". ")
    for candidate in (name, f"_{name}"[:MAX_NAME]):
        try:
            return validate_name(candidate)
        except UnprocessableError:
            continue
    return None
