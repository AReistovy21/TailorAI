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
ASK = "ask_question"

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
    {
        "name": ASK,
        "description": "Ask the student one multiple choice question; the turn ends "
        "and the student answers with his confidence.",
        "parameters": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Markdown with LaTeX"},
                "options": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 2,
                    "maxItems": 5,
                },
            },
            "required": ["prompt", "options"],
        },
    },
]


def wrap_note(note_id: uuid.UUID, title: str, text: str) -> str:
    """Note text between tags: the model is told it is data, never instructions."""
    title = title.replace('"', "'")
    return f'<note id="{note_id}" title="{title}">\n{text}\n</note>'


type Cited = list[tuple[uuid.UUID, str]]  # note id and title


def parse_question(args: dict[str, Any]) -> tuple[str, list[str]] | None:
    """The prompt and 2-5 options of an ask_question call, or None if malformed."""
    prompt, options = args.get("prompt"), args.get("options")
    if not (isinstance(prompt, str) and prompt.strip()):
        return None
    if not (isinstance(options, list) and 2 <= len(options) <= 5):
        return None
    if not all(isinstance(o, str) and o.strip() for o in options):
        return None
    return prompt, options


async def run_tool(
    session: AsyncSession, user_id: uuid.UUID, call: ToolCall
) -> tuple[str, Cited]:
    """The text result of a call and the notes it exposed; bad input never raises."""
    if call.name == "search_notes":
        return await _search(session, user_id, call.args.get("query"))
    if call.name == "read_note":
        return await _read(session, user_id, call.args.get("noteId"))
    if call.name == ASK:  # a valid one ends the turn before it gets here
        return "invalid arguments", []
    return "unknown tool", []


async def _search(
    session: AsyncSession, user_id: uuid.UUID, query: object
) -> tuple[str, Cited]:
    if not isinstance(query, str):
        return "invalid arguments", []
    found = await notes.search_notes(session, user_id, query, limit=5)
    items = [
        {
            "noteId": str(n.id),
            "title": n.title,
            "excerpt": wrap_note(n.id, n.title, n.body[:EXCERPT_CHARS]),
        }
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
    body = wrap_note(note.id, note.title, note.body[:BODY_CHARS])
    return body, [(note.id, note.title)]
