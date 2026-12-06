"""`{{input.x}}` / `{{nodes.id.x}}` placeholders filled from the run data.

Only dotted paths are looked up (keys of objects, indexes of lists); nothing
is evaluated, and a name starting with `_` is refused.
"""

import json
import re
from collections.abc import Mapping

from pydantic import JsonValue

_PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)\s*\}\}")


class TemplateError(ValueError):
    """A placeholder names a path that is not in the run data."""


def _lookup(path: str, data: Mapping[str, object]) -> object:
    value: object = data
    for part in path.split("."):
        if part.startswith("_"):
            raise TemplateError(f"name '{part}' is not allowed")
        if isinstance(value, Mapping) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            raise TemplateError(f"unknown path '{path}'")
    return value


def _text(value: object) -> str:
    return value if isinstance(value, str) else json.dumps(value)


def render(template: object, data: Mapping[str, object]) -> JsonValue:
    """`template` with every placeholder filled; a string that is one placeholder
    becomes the value itself (a list stays a list)."""
    if isinstance(template, str):
        whole = _PLACEHOLDER.fullmatch(template.strip())
        if whole is not None:
            return _lookup(whole.group(1), data)  # type: ignore[return-value]  # run data is JSON
        return _PLACEHOLDER.sub(lambda m: _text(_lookup(m.group(1), data)), template)
    if isinstance(template, list):
        return [render(item, data) for item in template]
    if isinstance(template, dict):
        return {str(k): render(v, data) for k, v in template.items()}
    return template  # type: ignore[return-value]  # node config is JSON
