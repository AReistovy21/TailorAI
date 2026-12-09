"""Slide text of a .pptx, read with the standard library only; never executed."""

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from app.core.errors import UnprocessableError

_SLIDE = re.compile(r"ppt/slides/slide(\d+)\.xml")
_MAX_SLIDE_BYTES = 10 * 1024 * 1024
_MAX_SLIDES = 1000


def _invalid(message: str) -> UnprocessableError:
    return UnprocessableError("invalid_pptx", message)


def _slide_text(zf: zipfile.ZipFile, name: str) -> str:
    with zf.open(name) as handle:
        data = handle.read(_MAX_SLIDE_BYTES + 1)
    if len(data) > _MAX_SLIDE_BYTES:
        raise _invalid("A slide is too large")
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise _invalid("A slide uses XML entities")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as error:
        raise _invalid("A slide is not valid XML") from error
    return "\n".join(t.text for t in root.iter() if t.tag.endswith("}t") and t.text)


def extract_pptx_text(path: Path) -> str:
    """Text of every slide in slide order, slides separated by a blank line."""
    try:
        with zipfile.ZipFile(path) as zf:
            slides = sorted(
                (int(m.group(1)), n)
                for n in zf.namelist()
                if (m := _SLIDE.fullmatch(n))
            )
            if len(slides) > _MAX_SLIDES:
                raise _invalid("Too many slides")
            return "\n\n".join(_slide_text(zf, n) for _, n in slides)
    except (zipfile.BadZipFile, OSError, RuntimeError, EOFError) as error:
        raise _invalid("The file is not a valid .pptx") from error
