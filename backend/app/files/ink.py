"""Render the ink of a handwritten note (Obsidian Handwriting JSON) to PNG pages.

Pure: bytes in, PNG bytes out. The JSON is untrusted, so sizes are capped.
"""

import io
import json
import math
import re
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageDraw

MAX_STROKES = 20_000
MAX_POINTS = 500_000
MAX_GROUPS = 6
MIN_GROUP_POINTS = 10
GAP = 600  # canvas px of empty space that starts a new group
MARGIN = 20
DARK = (30, 30, 30)
_HEX = re.compile(r"#[0-9a-fA-F]{6}")


class InkError(ValueError):
    """The ink file cannot be rendered."""


@dataclass(frozen=True)
class _Stroke:
    highlighter: bool
    color: tuple[int, int, int]
    width: float
    xy: list[tuple[float, float]]

    @property
    def left(self) -> float:
        return min(x for x, _ in self.xy)

    @property
    def right(self) -> float:
        return max(x for x, _ in self.xy)


def _color(raw: object, highlighter: bool) -> tuple[int, int, int]:
    if not isinstance(raw, str) or not _HEX.fullmatch(raw):
        return DARK
    r, g, b = (int(raw[i : i + 2], 16) for i in (1, 3, 5))
    # The dark theme writes near-white ink: it would vanish on a white page.
    return DARK if not highlighter and min(r, g, b) > 200 else (r, g, b)


def _number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _stroke(raw: object) -> _Stroke | None:
    if not isinstance(raw, dict):
        return None
    pts = raw.get("pts")
    if not isinstance(pts, list) or not pts or len(pts) % 4:
        return None
    if not all(_number(v) and math.isfinite(v) for v in pts):
        return None
    highlighter = raw.get("tool") == "highlighter"
    width = raw.get("width")
    good = isinstance(width, int | float) and 0 < width <= 100
    return _Stroke(
        highlighter,
        _color(raw.get("color"), highlighter),
        float(width) if isinstance(width, int | float) and good else 2.0,
        list(zip(pts[0::4], pts[1::4], strict=True)),
    )


def _load(raw: bytes) -> list[_Stroke]:
    try:
        data: Any = json.loads(raw)
    except (ValueError, RecursionError):
        raise InkError("not valid JSON") from None
    strokes = data.get("strokes") if isinstance(data, dict) else None
    if not isinstance(strokes, list):
        raise InkError("no strokes list")
    if len(strokes) > MAX_STROKES:
        raise InkError("too many strokes")
    total = sum(
        len(s["pts"]) // 4
        for s in strokes
        if isinstance(s, dict) and isinstance(s.get("pts"), list)
    )
    if total > MAX_POINTS:
        raise InkError("too many points")
    return [s for s in map(_stroke, strokes) if s is not None]


def _groups(strokes: list[_Stroke]) -> list[list[_Stroke]]:
    groups: list[list[_Stroke]] = []
    right = 0.0
    for s in sorted(strokes, key=lambda s: (s.left + s.right) / 2):
        if groups and s.left - right <= GAP:
            groups[-1].append(s)
            right = max(right, s.right)
        else:
            groups.append([s])
            right = s.right
    big = [g for g in groups if sum(len(s.xy) for s in g) >= MIN_GROUP_POINTS]
    return big[:MAX_GROUPS]


def _draw(group: list[_Stroke]) -> bytes:
    xs = [x for s in group for x, _ in s.xy]
    ys = [y for s in group for _, y in s.xy]
    x0, y0 = min(xs) - MARGIN, min(ys) - MARGIN
    w, h = max(xs) + MARGIN - x0, max(ys) + MARGIN - y0
    scale = min(2400 / w, 1600 / h, 3.0)
    size = (max(1, int(w * scale)), max(1, int(h * scale)))
    page = Image.new("RGBA", size, "white")
    marks = Image.new("RGBA", size, (255, 255, 255, 0))

    def line(
        layer: Image.Image, s: _Stroke, fill: tuple[int, ...], min_width: int
    ) -> None:
        xy = [((x - x0) * scale, (y - y0) * scale) for x, y in s.xy]
        ImageDraw.Draw(layer).line(
            xy * 2 if len(xy) == 1 else xy,
            fill=fill,
            width=max(min_width, int(s.width * scale * 1.6)),
            joint="curve",
        )

    for s in group:
        if s.highlighter:  # drawn first and translucent, so it never hides the words
            line(marks, s, (*s.color, 102), 14)
    page = Image.alpha_composite(page, marks).convert("RGB")
    for s in group:
        if not s.highlighter:
            line(page, s, s.color, 2)
    out = io.BytesIO()
    page.save(out, format="PNG")
    return out.getvalue()


def render(raw: bytes) -> list[bytes]:
    """One PNG per block of writing, left to right; [] when nothing is readable."""
    return [_draw(g) for g in _groups(_load(raw))]
