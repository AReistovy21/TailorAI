"""Turn a Drive file name into a name the Files feature accepts."""

import re
import unicodedata
from pathlib import Path

from app.core.errors import UnprocessableError
from app.files.paths import MAX_NAME, validate_name

MAX_NAME_BYTES = 255
_BAD = re.compile(r'[\x00-\x1f<>:"/\|?*]')
# DEL, C1 controls, bidi marks and overrides, zero-width characters, BOM.
_INVISIBLE = re.compile("[\x7f-\x9f​-‏‪-‮⁠-⁤⁦-⁩﻿]")


def fit(stem: str, suffix: str) -> str:
    """`stem + suffix` cut at a character boundary to the char and byte caps."""
    while (
        len(stem + suffix) > MAX_NAME or len((stem + suffix).encode()) > MAX_NAME_BYTES
    ):
        stem = stem[:-1]
    return stem + suffix


def sanitize_name(raw: str) -> str | None:
    """A valid one-segment name from `raw`, or None when nothing usable is left."""
    # NFKC first: "COM¹" must meet the reserved-name check as "COM1".
    text = _INVISIBLE.sub("", unicodedata.normalize("NFKC", raw))
    name = _BAD.sub("_", text).strip(". ")
    if not name:
        return None
    suffix = Path(name).suffix
    suffix = suffix if len(suffix) <= 10 else ""
    name = fit(name[: len(name) - len(suffix)], suffix).strip(". ")
    for candidate in (name, fit("_" + name, "")):
        try:
            return validate_name(candidate)
        except UnprocessableError:
            continue
    return None
