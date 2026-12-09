"""Turn user text into a literal LIKE pattern."""

BACKSLASH = "\\"


def contains_pattern(text: str) -> str:
    """`%text%` with backslash, percent and underscore escaped (escape=BACKSLASH)."""
    escaped = (
        text.replace(BACKSLASH, BACKSLASH * 2)
        .replace("%", BACKSLASH + "%")
        .replace("_", BACKSLASH + "_")
    )
    return f"%{escaped}%"
