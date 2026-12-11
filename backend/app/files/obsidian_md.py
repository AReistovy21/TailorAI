"""Translation layer for imported Obsidian notes: Obsidian syntax to plain Markdown.

Pure text in, text out. Fenced code is never touched; inline code is kept as is.
`![[image.png]]` embeds stay: the editor resolves them by name when the note opens.
"""

import re

_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_CALLOUT = re.compile(r"^\s*>\s*\[!([\w-]+)\][+-]?[ \t]*(.*)$")
_QUOTED = re.compile(r"^\s*>")
_UNQUOTE = re.compile(r"^\s*>[ \t]?")
_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)[ \t]*$")
_BULLET = re.compile(r"^(\s*)[*+][ \t]+(\S.*)$")
_RULE = re.compile(r"^\s*(?:\*[ \t]*){3,}$")
_WIKILINK = re.compile(r"(?<!!)\[\[([^\]|]+)(?:\|([^\]]*))?\]\]")
_COMMENT = re.compile(r"%%.*?%%")
_CODE_SPAN = re.compile(r"(`+[^`]*`+)")


def _callout(lines: list[str], start: int) -> tuple[list[str], int]:
    """The callout starting at `start` as plain Markdown, and the index after it."""
    match = _CALLOUT.match(lines[start])
    assert match is not None
    kind, title = match.group(1).lower(), match.group(2).strip()
    end = start + 1
    while end < len(lines) and _QUOTED.match(lines[end]):
        end += 1
    body = [_UNQUOTE.sub("", line, count=1) for line in lines[start + 1 : end]]
    if title.startswith("#"):
        # A section container: its title is a heading and its content is the section.
        return [title, *body], end
    label = f"**{kind.capitalize()}**" + (f" {title}" if title else "")
    return [f"> {label}", *(f"> {line}".rstrip() for line in body)], end


def _inline(line: str) -> str:
    """Note links and comments, outside inline code."""
    parts = _CODE_SPAN.split(line)
    for i in range(0, len(parts), 2):
        text = _COMMENT.sub("", parts[i])
        parts[i] = _WIKILINK.sub(lambda m: (m.group(2) or m.group(1)).strip(), text)
    return "".join(parts)


def _block(line: str) -> str:
    """Headings with one space after the hashes, `*` and `+` bullets as `-`."""
    heading = _HEADING.match(line)
    if heading:
        return f"{heading.group(1)} {heading.group(2)}".rstrip()
    if _RULE.match(line):
        return line
    return _BULLET.sub(r"\1- \2", line)


def to_markdown(text: str) -> str:
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    fence: str | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        mark = _FENCE.match(line)
        if fence is not None:
            out.append(line)
            if (
                mark
                and mark.group(1)[0] == fence[0]
                and len(mark.group(1)) >= len(fence)
            ):
                fence = None
            i += 1
        elif mark:
            fence = mark.group(1)
            out.append(line)
            i += 1
        elif _CALLOUT.match(line):
            block, i = _callout(lines, i)
            # A callout block still needs the other rules.
            out.extend(to_markdown("\n".join(block)).split("\n"))
        else:
            out.append(_block(_inline(line)))
            i += 1
    return "\n".join(out)
