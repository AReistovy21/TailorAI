"""Study dashboard of one user: areas and their programme, events, sessions."""

import calendar
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    ConflictError,
    DomainError,
    NotFoundError,
    UnprocessableError,
)
from app.files import service as files
from app.files.models import FileEntry
from app.study import program
from app.study.models import StudyArea, StudyEvent, StudySession
from app.study.schemas import (
    Area,
    AreaPatch,
    EventCreate,
    EventPatch,
    NextExam,
    Program,
    ProgramItem,
    SessionCreate,
)
from app.tutor.model import ChatModel, TextDelta

PROMPT = (Path(__file__).parent / "prompts" / "extract.md").read_text(encoding="utf-8")
TEXT_CHARS = 20000  # programme text sent to the model
MAX_TOPICS = 80
MAX_TOPIC_CHARS = 200
PROGRAM_NAME = "Programma.md"


class ModelFailedError(DomainError):
    status = 502


# --- areas ---


async def _area(
    session: AsyncSession, user_id: uuid.UUID, folder_id: uuid.UUID
) -> StudyArea:
    area = await session.scalar(
        select(StudyArea).where(
            StudyArea.user_id == user_id,
            StudyArea.folder_id == folder_id,
            StudyArea.folder_id.in_(
                select(FileEntry.id).where(files.visible_clause(user_id))
            ),
        )
    )
    if area is None:
        raise NotFoundError("area_not_found", "Area not found")
    return area


async def _owned_folder(
    session: AsyncSession, user_id: uuid.UUID, folder_id: uuid.UUID
) -> FileEntry:
    folder = await files.get_visible_entry(session, user_id, folder_id)
    if folder.kind != "folder":
        raise UnprocessableError("not_a_folder", "The id is not a folder")
    return folder


async def _items(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, area: StudyArea
) -> tuple[list[program.Item], str | None]:
    """The checklist and the kind of the programme file (None without one)."""
    if area.program_file_id is None:
        return [], None
    try:
        entry = await files.get_visible_entry(session, user_id, area.program_file_id)
    except NotFoundError:  # hidden or deleted programme file: show an empty one
        return [], None
    if entry.kind != "md":
        return [], entry.kind
    try:
        text = await files.read_md(session, user_id, data_dir, entry.id)
    except NotFoundError:  # file gone from disk: show an empty programme
        return [], "md"
    return program.parse(text), "md"


async def _read_area(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, area: StudyArea
) -> Area:
    folder = await files.get_visible_entry(session, user_id, area.folder_id)
    items, _ = await _items(session, user_id, data_dir, area)
    nxt = await session.scalar(
        select(StudyEvent)
        .where(
            StudyEvent.user_id == user_id,
            StudyEvent.area_folder_id == area.folder_id,
            StudyEvent.date >= date.today(),
        )
        .order_by(StudyEvent.date, StudyEvent.time.nulls_last())
        .limit(1)
    )
    mine = (
        StudySession.user_id == user_id,
        StudySession.area_folder_id == area.folder_id,
    )
    last = await session.scalar(select(func.max(StudySession.started_at)).where(*mine))
    week = await session.scalar(
        select(func.count())
        .select_from(StudySession)
        .where(*mine, StudySession.started_at >= datetime.now(UTC) - timedelta(days=7))
    )
    return Area(
        folder_id=area.folder_id,
        name=folder.name,
        path=folder.rel_path,
        program_file_id=area.program_file_id,
        topics_total=len(items),
        topics_done=sum(i.done for i in items),
        percent=program.percent(items),
        next_exam=NextExam(id=nxt.id, title=nxt.title, date=nxt.date) if nxt else None,
        last_studied_at=last,
        sessions7d=week or 0,
    )


async def list_areas(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path
) -> list[Area]:
    rows = list(
        await session.scalars(
            select(StudyArea)
            .where(StudyArea.user_id == user_id)
            .order_by(StudyArea.created_at)
        )
    )
    hidden = await files.hidden_ids(session, user_id, [a.folder_id for a in rows])
    return [
        await _read_area(session, user_id, data_dir, a)
        for a in rows
        if a.folder_id not in hidden
    ]


async def get_area(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, folder_id: uuid.UUID
) -> Area:
    return await _read_area(
        session, user_id, data_dir, await _area(session, user_id, folder_id)
    )


async def create_area(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, folder_id: uuid.UUID
) -> Area:
    await _owned_folder(session, user_id, folder_id)
    exists = await session.scalar(
        select(StudyArea.id).where(
            StudyArea.user_id == user_id, StudyArea.folder_id == folder_id
        )
    )
    if exists:
        raise ConflictError("area_exists", "This folder is already an area")
    area = StudyArea(user_id=user_id, folder_id=folder_id)
    session.add(area)
    await session.commit()
    return await _read_area(session, user_id, data_dir, area)


async def _check_program_file(
    session: AsyncSession, user_id: uuid.UUID, file_id: uuid.UUID
) -> None:
    entry = await files.get_visible_entry(session, user_id, file_id)
    if entry.kind not in ("md", "pdf"):
        raise UnprocessableError(
            "wrong_kind", "The programme must be an md or pdf file"
        )


async def patch_area(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    folder_id: uuid.UUID,
    data: AreaPatch,
) -> Area:
    area = await _area(session, user_id, folder_id)
    if data.program_file_id is not None:
        await _check_program_file(session, user_id, data.program_file_id)
    area.program_file_id = data.program_file_id
    await session.commit()
    return await _read_area(session, user_id, data_dir, area)


async def delete_area(
    session: AsyncSession, user_id: uuid.UUID, folder_id: uuid.UUID
) -> None:
    await session.delete(await _area(session, user_id, folder_id))
    await session.commit()


# --- programme ---


async def _program(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, area: StudyArea
) -> Program:
    items, kind = await _items(session, user_id, data_dir, area)
    return Program(
        file_id=area.program_file_id,
        items=[ProgramItem(index=i.index, text=i.text, done=i.done) for i in items],
        percent=program.percent(items),
        needs_extraction=kind is not None and not items,
    )


async def get_program(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, folder_id: uuid.UUID
) -> Program:
    return await _program(
        session, user_id, data_dir, await _area(session, user_id, folder_id)
    )


async def set_item(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    folder_id: uuid.UUID,
    index: int,
    done: bool,
) -> Program:
    area = await _area(session, user_id, folder_id)
    entry = (
        await files.get_visible_entry(session, user_id, area.program_file_id)
        if area.program_file_id
        else None
    )
    if entry is None or entry.kind != "md":
        raise UnprocessableError("no_checklist", "The programme is not a Markdown file")
    text = await files.read_md(session, user_id, data_dir, entry.id)
    await files.write_md(
        session, user_id, data_dir, entry.id, program.set_done(text, index, done)
    )
    return await _program(session, user_id, data_dir, area)


def _topics(reply: str) -> list[str]:
    """One topic per line; list markers, numbers and code fences are dropped."""
    topics: list[str] = []
    for line in reply.splitlines():
        text = line.strip().removeprefix("-").removeprefix("*").strip()
        text = text.removeprefix("[ ]").removeprefix("[x]").strip()
        head, dot, rest = text.partition(". ")
        text = rest.strip() if dot and head.isdigit() else text
        if text and not text.startswith("`"):
            topics.append(text[:MAX_TOPIC_CHARS])
    return topics[:MAX_TOPICS]


async def extract_program(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    folder_id: uuid.UUID,
    model: ChatModel,
) -> Program:
    area = await _area(session, user_id, folder_id)
    if area.program_file_id is None:
        raise UnprocessableError("no_program_file", "Choose a programme file first")
    source = await files.load_sources(
        session, user_id, data_dir, [area.program_file_id], max_chars=TEXT_CHARS
    )
    if not source or not source[0].text.strip():
        raise UnprocessableError("no_text", "The programme file has no text to read")
    content = f'<note id="{source[0].id}">\n{source[0].text}\n</note>'
    reply = ""
    async for piece in model.stream(PROMPT, [{"role": "user", "content": content}], []):
        if isinstance(piece, TextDelta):
            reply += piece.text
    topics = _topics(reply)
    if not topics:
        raise ModelFailedError("extraction_failed", "The model returned no topics")
    folder = await files.get_entry(session, user_id, folder_id)
    name = await files._free_name(session, user_id, folder, PROGRAM_NAME)  # noqa: SLF001
    entry = await files.create_document(
        session,
        user_id,
        data_dir,
        folder_id,
        name,
        "\n".join(f"- [ ] {t}" for t in topics) + "\n",
    )
    area.program_file_id = entry.id
    await session.commit()
    return await _program(session, user_id, data_dir, area)


# --- events ---


async def _check_folder(
    session: AsyncSession, user_id: uuid.UUID, folder_id: uuid.UUID | None
) -> None:
    if folder_id is not None:
        await _owned_folder(session, user_id, folder_id)


async def list_events(
    session: AsyncSession, user_id: uuid.UUID, start: date | None, end: date | None
) -> list[StudyEvent]:
    today = date.today()
    if start is None:
        start = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    if end is None:
        nxt = (today.replace(day=28) + timedelta(days=35)).replace(day=1)
        end = nxt.replace(day=calendar.monthrange(nxt.year, nxt.month)[1])
    rows = await session.scalars(
        select(StudyEvent)
        .where(
            StudyEvent.user_id == user_id,
            StudyEvent.date >= start,
            StudyEvent.date <= end,
            or_(
                StudyEvent.area_folder_id.is_(None),
                StudyEvent.area_folder_id.in_(
                    select(FileEntry.id).where(files.visible_clause(user_id))
                ),
            ),
        )
        .order_by(StudyEvent.date, StudyEvent.time.nulls_first(), StudyEvent.created_at)
    )
    return list(rows)


async def create_event(
    session: AsyncSession, user_id: uuid.UUID, data: EventCreate
) -> StudyEvent:
    await _check_folder(session, user_id, data.area_folder_id)
    event = StudyEvent(
        user_id=user_id,
        title=data.title,
        date=data.date,
        time=data.time,
        area_folder_id=data.area_folder_id,
        note=data.note,
    )
    session.add(event)
    await session.commit()
    await session.refresh(event)
    return event


async def _event(
    session: AsyncSession, user_id: uuid.UUID, event_id: uuid.UUID
) -> StudyEvent:
    event = await session.get(StudyEvent, event_id)
    if event is None or event.user_id != user_id:
        raise NotFoundError("event_not_found", "Event not found")
    return event


async def patch_event(
    session: AsyncSession, user_id: uuid.UUID, event_id: uuid.UUID, data: EventPatch
) -> StudyEvent:
    event = await _event(session, user_id, event_id)
    sent = data.model_fields_set
    if "area_folder_id" in sent:
        await _check_folder(session, user_id, data.area_folder_id)
        event.area_folder_id = data.area_folder_id
    if data.title is not None:
        event.title = data.title
    if data.date is not None:
        event.date = data.date
    if "time" in sent:
        event.time = data.time
    if "note" in sent:
        event.note = data.note
    await session.commit()
    await session.refresh(event)
    return event


async def delete_event(
    session: AsyncSession, user_id: uuid.UUID, event_id: uuid.UUID
) -> str | None:
    """Delete the event; its Google Calendar id, so the caller can drop it there."""
    event = await _event(session, user_id, event_id)
    google_id = event.google_event_id
    await session.delete(event)
    await session.commit()
    return google_id


# --- sessions ---


async def list_sessions(
    session: AsyncSession, user_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[tuple[StudySession, str]], int]:
    where = (StudySession.user_id == user_id) & StudySession.area_folder_id.in_(
        select(FileEntry.id).where(files.visible_clause(user_id))
    )
    total = await session.scalar(
        select(func.count()).select_from(StudySession).where(where)
    )
    rows = await session.execute(
        select(StudySession, FileEntry.name)
        .join(FileEntry, FileEntry.id == StudySession.area_folder_id)
        .where(where)
        .order_by(StudySession.started_at.desc(), StudySession.id)
        .limit(limit)
        .offset(offset)
    )
    return [(s, n) for s, n in rows], total or 0


async def create_session(
    session: AsyncSession, user_id: uuid.UUID, data: SessionCreate
) -> tuple[StudySession, str]:
    await _area(session, user_id, data.area_folder_id)
    folder = await files.get_visible_entry(session, user_id, data.area_folder_id)
    row = StudySession(
        user_id=user_id,
        area_folder_id=data.area_folder_id,
        kind=data.kind,
        ref_id=data.ref_id,
        label=data.label or None,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row, folder.name
