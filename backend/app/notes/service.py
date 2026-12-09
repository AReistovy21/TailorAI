"""Notes of one user. Every function takes the owner id: nobody reads another's."""

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.like import BACKSLASH, contains_pattern
from app.notes.models import Note

_NOT_FOUND = ("note_not_found", "Note not found")


async def create_note(
    session: AsyncSession,
    user_id: uuid.UUID,
    title: str,
    body: str = "",
    source_kind: str = "manual",
    source_ref: str | None = None,
) -> Note:
    note = Note(
        user_id=user_id,
        title=title,
        body=body,
        source_kind=source_kind,
        source_ref=source_ref,
    )
    session.add(note)
    await session.commit()
    await session.refresh(note)
    return note


async def get_note(
    session: AsyncSession, user_id: uuid.UUID, note_id: uuid.UUID
) -> Note:
    note = await session.get(Note, note_id)
    if note is None or note.user_id != user_id:
        raise NotFoundError(*_NOT_FOUND)
    return note


async def list_notes(
    session: AsyncSession, user_id: uuid.UUID, limit: int = 50, offset: int = 0
) -> tuple[list[Note], int]:
    where = Note.user_id == user_id
    total = await session.scalar(select(func.count()).select_from(Note).where(where))
    rows = await session.scalars(
        select(Note)
        .where(where)
        .order_by(Note.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def update_note(
    session: AsyncSession,
    user_id: uuid.UUID,
    note_id: uuid.UUID,
    title: str | None = None,
    body: str | None = None,
) -> Note:
    note = await get_note(session, user_id, note_id)
    if title is not None:
        note.title = title
    if body is not None:
        note.body = body
    await session.commit()
    await session.refresh(note)
    return note


async def delete_note(
    session: AsyncSession, user_id: uuid.UUID, note_id: uuid.UUID
) -> None:
    await session.delete(await get_note(session, user_id, note_id))
    await session.commit()


async def find_by_source(
    session: AsyncSession, user_id: uuid.UUID, source_kind: str, source_ref: str
) -> Note | None:
    """The note a file was imported into before, so a re-import updates it."""
    return await session.scalar(
        select(Note).where(
            Note.user_id == user_id,
            Note.source_kind == source_kind,
            Note.source_ref == source_ref,
        )
    )


async def search_notes(
    session: AsyncSession, user_id: uuid.UUID, query: str, limit: int = 5
) -> list[Note]:
    """Notes whose title or text holds any word of the query, best match first."""
    words = [w for w in query.lower().split() if len(w) > 2][:8]
    if not words:
        return []
    hits = [or_(Note.title.ilike(f"%{w}%"), Note.body.ilike(f"%{w}%")) for w in words]
    # shortcut: ILIKE ranking by count of matched words in Python, a full-text
    # index when a user has thousands of notes.
    rows = list(
        await session.scalars(select(Note).where(Note.user_id == user_id, or_(*hits)))
    )

    def score(n: Note) -> int:
        text = f"{n.title} {n.body}".lower()
        return sum(w in text for w in words)

    return sorted(rows, key=score, reverse=True)[:limit]


async def search_titles(
    session: AsyncSession, user_id: uuid.UUID, query: str, limit: int
) -> list[Note]:
    """Notes whose title contains the text, newest first."""
    pattern = contains_pattern(query)
    rows = await session.scalars(
        select(Note)
        .where(Note.user_id == user_id, Note.title.ilike(pattern, escape=BACKSLASH))
        .order_by(Note.updated_at.desc())
        .limit(limit)
    )
    return list(rows)
