"""The tools the tutor model may call; they only see the owner's md and pdf files."""

import json
import logging
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.files import service as files
from app.files.models import FileEntry
from app.knowledge.store import KnowledgeStore
from app.tutor.model import ToolCall

log = logging.getLogger(__name__)
EXCERPT_CHARS = 300
PASSAGE_CHARS = 3000
BODY_CHARS = 20000
NOT_FOUND = "note not found"
ASK = "ask_question"
PLAN = "propose_plan"
PLAN_STEPS = (3, 8)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_notes",
        "description": "Search the student's files (md, pdf); up to 5 matches "
        "with an excerpt.",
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
        "description": "Read the full text of one file by its noteId (a file id).",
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
    {
        "name": PLAN,
        "description": "Propose the research plan to the user; the turn ends and "
        "the user may edit and approve it.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "maxLength": 120},
                "goal": {"type": "string", "maxLength": 500},
                "steps": {
                    "type": "array",
                    "minItems": PLAN_STEPS[0],
                    "maxItems": PLAN_STEPS[1],
                    "items": {
                        "type": "object",
                        "properties": {
                            "question": {
                                "type": "string",
                                "minLength": 3,
                                "maxLength": 300,
                            }
                        },
                        "required": ["question"],
                    },
                },
            },
            "required": ["title", "goal", "steps"],
        },
    },
]


def wrap_note(note_id: uuid.UUID, title: str, text: str, path: str = "") -> str:
    """File text between tags: the model is told it is data, never instructions."""
    title, path = title.replace('"', "'"), path.replace('"', "'")
    return f'<note id="{note_id}" title="{title}" path="{path}">\n{text}\n</note>'


type Cited = list[tuple[uuid.UUID, str, str]]  # file id, title and path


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


def _text(value: object, limit: int, least: int = 1) -> str | None:
    if isinstance(value, str) and least <= len(value.strip()) and len(value) <= limit:
        return value
    return None


def parse_plan(args: dict[str, object]) -> tuple[str, str, list[str]] | None:
    """Title, goal and the step questions of a propose_plan call, or None."""
    title, goal = _text(args.get("title"), 120), _text(args.get("goal"), 500)
    steps = args.get("steps")
    if title is None or goal is None or not isinstance(steps, list):
        return None
    if not PLAN_STEPS[0] <= len(steps) <= PLAN_STEPS[1]:
        return None
    questions = [
        _text(s.get("question"), 300, 3) if isinstance(s, dict) else None for s in steps
    ]
    found = [q for q in questions if q is not None]
    return (title, goal, found) if len(found) == len(steps) else None


async def run_tool(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    call: ToolCall,
    store: KnowledgeStore | None = None,
) -> tuple[str, Cited]:
    """The text result of a call and the files it exposed; bad input never raises."""
    if call.name == "search_notes":
        return await _search(session, user_id, data_dir, call.args.get("query"), store)
    if call.name == "read_note":
        return await _read(session, user_id, data_dir, call.args.get("noteId"))
    if call.name in (ASK, PLAN):  # a valid one ends the turn before it gets here
        return "invalid arguments", []
    return "unknown tool", []


async def _semantic(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    query: str,
    store: KnowledgeStore,
) -> tuple[list[files.SourceText], dict[uuid.UUID, str]]:
    """Knowledge Base hits that are this user's files and visible now, and the
    passages found per file; empty on error."""
    try:
        hits = await store.retrieve(user_id, query, 8)
    except Exception as error:  # noqa: BLE001 - the keyword search still answers
        log.warning("knowledge retrieve failed: %s", type(error).__name__)
        return [], {}
    ids: list[uuid.UUID] = []
    passages: dict[uuid.UUID, str] = {}
    for hit in hits:
        try:
            file_id = uuid.UUID(hit.file_id)
        except ValueError:
            continue
        ids.append(file_id)
        passages[file_id] = f"{passages.get(file_id, '')}\n{hit.text}".strip()
    ids = list(dict.fromkeys(ids))
    if not ids:
        return [], {}
    # never trust the store: the owner and the visibility are checked here
    allowed = set(
        await session.scalars(
            select(FileEntry.id).where(
                FileEntry.user_id == user_id,
                FileEntry.id.in_(ids),
                FileEntry.kind.in_(("md", "pdf")),
                files.visible_clause(user_id),
            )
        )
    )
    sources = await files.load_sources(
        session, user_id, data_dir, [i for i in ids if i in allowed], strict=False
    )
    return sources, {i: passages[i] for i in allowed}


async def _search(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    query: object,
    store: KnowledgeStore | None = None,
) -> tuple[str, Cited]:
    if not isinstance(query, str):
        return "invalid arguments", []
    found = await files.search_sources(session, user_id, data_dir, query, limit=5)
    passages: dict[uuid.UUID, str] = {}
    if store is not None:
        extra, passages = await _semantic(session, user_id, data_dir, query, store)
        seen = {n.id for n in found}
        found += [n for n in extra if n.id not in seen]
    # The passages are what the search found; a scanned PDF has no text on disk.
    items = [
        {
            "noteId": str(n.id),
            "title": n.title,
            "path": n.path,
            "excerpt": wrap_note(
                n.id,
                n.title,
                passages[n.id][:PASSAGE_CHARS]
                if n.id in passages
                else n.text[:EXCERPT_CHARS],
                n.path,
            ),
        }
        for n in found
    ]
    return json.dumps(items), [(n.id, n.title, n.path) for n in found]


async def _read(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, note_id: object
) -> tuple[str, Cited]:
    try:
        entry = await files.get_entry(session, user_id, uuid.UUID(str(note_id)))
        if entry.kind not in ("md", "pdf"):
            return NOT_FOUND, []
        (source,) = await files.load_sources(
            session, user_id, data_dir, [entry.id], max_chars=BODY_CHARS
        )
    except (ValueError, NotFoundError):
        return NOT_FOUND, []
    body = wrap_note(source.id, source.title, source.text, source.path)
    return body, [(source.id, source.title, source.path)]
