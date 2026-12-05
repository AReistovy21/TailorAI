"""Normalization of the ndjson events `dsh headless --json` prints on stdout.

The event shape is the one of dsh 0.2.3-alpha.4 (the P8.2 spike report,
kept outside the repository, section 2); dsh has no schema version field,
so `tests/test_harness_events.py` is the tripwire for a changed shape.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import IO

EVENT_TYPES: frozenset[str] = frozenset(
    {
        "session",
        "status",
        "thinking",
        "text",
        "tool_call",
        "tool_result",
        "final",
        "error",
    }
)
# dsh itself cuts strings at 8 KiB and lines at 32 KiB (`final` exempt).
MAX_STRING_CHARS: int = 8192
MAX_LINE_BYTES: int = 262_144

type Event = dict[str, object]


def read_lines(
    stream: IO[bytes], max_bytes: int = MAX_LINE_BYTES
) -> Iterator[bytes | None]:
    """Yield each line without its line ending; `None` for a line over `max_bytes`.

    An oversized line is read to its end in bounded chunks and dropped, so one
    huge line never sits in memory.
    """
    chunk = max_bytes + 2  # room for a CRLF after a line of exactly max_bytes
    while True:
        line = stream.readline(chunk)
        if not line:
            return
        oversized = len(line) == chunk and not line.endswith(b"\n")
        if oversized:
            while (rest := stream.readline(max_bytes)) and not rest.endswith(b"\n"):
                pass
        stripped = line.rstrip(b"\r\n")
        if oversized or len(stripped) > max_bytes:
            yield None
        elif stripped:  # blank lines carry nothing
            yield stripped


def truncate_strings(value: object, limit: int = MAX_STRING_CHARS) -> object:
    """A copy of a JSON value with every string cut to `limit` characters."""
    if isinstance(value, str):
        return value[:limit]
    if isinstance(value, list):
        return [truncate_strings(item, limit) for item in value]
    if isinstance(value, dict):
        return {str(k)[:limit]: truncate_strings(v, limit) for k, v in value.items()}
    return value


def _without_host_paths(raw: dict[str, object]) -> dict[str, object]:
    """The event without `session.cwd`, an absolute host path."""
    if raw.get("type") != "session":
        return raw
    return {k: v for k, v in raw.items() if k != "cwd"}


@dataclass
class EventParser:
    """Turns raw lines into contract `HarnessEvent`s and counts what it drops."""

    count: int = 0
    malformed: int = 0
    unknown: int = 0

    def parse(self, line: bytes | None, now: datetime) -> Event | None:
        """The normalized event, or None for a malformed or unknown line."""
        if line is None:
            self.malformed += 1
            return None
        try:
            raw: object = json.loads(line.decode("utf-8"))
        except ValueError:  # UnicodeDecodeError and JSONDecodeError
            self.malformed += 1
            return None
        if not isinstance(raw, dict) or not isinstance(raw.get("type"), str):
            self.malformed += 1
            return None
        if raw["type"] not in EVENT_TYPES:
            self.unknown += 1
            return None
        event: Event = {
            "index": self.count,
            "type": raw["type"],
            "at": now.isoformat().replace("+00:00", "Z"),
            "data": truncate_strings(_without_host_paths(raw)),
        }
        self.count += 1
        return event


def _data(event: Event) -> dict[str, object]:
    data = event.get("data")
    return data if isinstance(data, dict) else {}


def final_reason(event: Event) -> str | None:
    """`reason.kind` of a `final` event; None for other events or no reason."""
    if event.get("type") != "final":
        return None
    reason = _data(event).get("reason")
    kind = reason.get("kind") if isinstance(reason, dict) else None
    return kind if isinstance(kind, str) else None


def log_line(event: Event) -> str:
    """One short job-log line: type, index and tool or reason; never any text."""
    summary: dict[str, object] = {"event": event["type"], "index": event["index"]}
    tool = _data(event).get("tool")
    if event["type"] == "tool_call" and isinstance(tool, str):
        summary["tool"] = tool[:100]
    if event["type"] == "final":
        summary["reason"] = final_reason(event)
    return json.dumps(summary)
