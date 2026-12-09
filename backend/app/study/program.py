"""The programme is a Markdown checklist: `- [ ] topic` / `- [x] topic`, any nesting."""

import re
from dataclasses import dataclass

from app.core.errors import UnprocessableError

_ITEM = re.compile(r"^(\s*-\s+\[)([ xX])(\]\s+)(\S.*?)\s*$")


@dataclass(frozen=True)
class Item:
    index: int
    text: str
    done: bool


def _matches(text: str) -> list[tuple[int, re.Match[str]]]:
    return [
        (n, m) for n, line in enumerate(text.splitlines()) if (m := _ITEM.match(line))
    ]


def parse(text: str) -> list[Item]:
    return [Item(i, m[4], m[2] != " ") for i, (_, m) in enumerate(_matches(text))]


def percent(items: list[Item]) -> int | None:
    if not items:
        return None
    return round(sum(i.done for i in items) * 100 / len(items))


def set_done(text: str, index: int, done: bool) -> str:
    """Rewrite the box of checklist item `index` only; line endings stay."""
    found = _matches(text)
    if not 0 <= index < len(found):
        raise UnprocessableError("invalid_index", "There is no checklist item here")
    line_no, m = found[index]
    lines = text.splitlines(keepends=True)
    box = m.start(2)
    line = lines[line_no]
    lines[line_no] = f"{line[:box]}{'x' if done else ' '}{line[box + 1 :]}"
    return "".join(lines)
