"""The two tools the tutor model may call; they only see the owner's notes."""

import json
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.notes import service as notes
from app.tutor.model import ToolCall

EXCERPT_CHARS = 300
BODY_CHARS = 20000
NOT_FOUND = "note not found"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_notes",
        "description": "Search the student's notes; up to 5 matches with an excerpt.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Words to look for"}
            },
            "required": ["query"],
        },
    },
    {
        "name": "read_note",
        "description": "Read the full text of one note by its noteId.",
        "parameters": {
            "type": "object",
            "properties": {
                "noteId": {"type": "string", "description": "Id from search_notes"}
            },
            "required": ["noteId"],
        },
    },
]

type Cited = list[tuple[uuid.UUID, str]]  # note id and title


async def run_tool(
    session: AsyncSession, user_id: uuid.UUID, call: ToolCall
) -> tuple[str, Cited]:
    """The text result of a call and the notes it exposed; bad input never raises."""
    if call.name == "search_notes":
        return await _search(session, user_id, call.args.get("query"))
    if call.name == "read_note":
        return await _read(session, user_id, call.args.get("noteId"))
    return "unknown tool", []


async def _search(
    session: AsyncSession, user_id: uuid.UUID, query: object
) -> tuple[str, Cited]:
    if not isinstance(query, str):
        return "invalid arguments", []
    found = await notes.search_notes(session, user_id, query, limit=5)
    items = [
        {"noteId": str(n.id), "title": n.title, "excerpt": n.body[:EXCERPT_CHARS]}
        for n in found
    ]
    return json.dumps(items), [(n.id, n.title) for n in found]


async def _read(
    session: AsyncSession, user_id: uuid.UUID, note_id: object
) -> tuple[str, Cited]:
    try:
        note = await notes.get_note(session, user_id, uuid.UUID(str(note_id)))
    except (ValueError, NotFoundError):
        return NOT_FOUND, []
    return note.body[:BODY_CHARS], [(note.id, note.title)]
