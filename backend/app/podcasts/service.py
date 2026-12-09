"""Podcasts of one user: CRUD and script generation with the user's model."""

import asyncio
import re
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    NotFoundError,
    ServiceUnavailableError,
    UnprocessableError,
)
from app.exams.service import ModelFailedError
from app.files import service as files
from app.files.service import SourceText
from app.podcasts.models import Podcast
from app.podcasts.schemas import GenerateBody, Segment
from app.podcasts.tts import Tts
from app.tutor.model import ChatModel, TextDelta
from app.tutor.tools import wrap_note

NOTE_CHARS = 20000  # per file, as in the exams
SEGMENT_CHARS = 700
MIN_SEGMENT_CHARS = 20  # shorter lines are merged into the previous one
MIN_SEGMENTS = 3
CHUNK_MIN_CHARS = 3000  # below this a long podcast still takes one call
WORDS = {"short": 600, "medium": 1500, "long": 3000}
PROMPT = Path(__file__).parent / "prompts" / "10-generate.md"
LINE = re.compile(r"^\s*([AB])\s*:\s*(.+?)\s*$")


ITALIAN = {"il", "di", "che", "per", "con", "una", "non", "sono", "della", "questo"}
ENGLISH = {"the", "of", "and", "is", "to", "that", "for", "with", "this", "are"}


def detect_language(text: str) -> str:
    """Italian unless clearly more common English words than Italian ones."""
    words = re.findall(r"[a-zà-ù]+", text.lower())
    it = sum(w in ITALIAN for w in words)
    return "en" if sum(w in ENGLISH for w in words) > it else "it"


def parse_script(text: str, style: str) -> list[Segment]:
    """Strict parse of `A: ...` / `B: ...` lines; other lines are dropped."""
    out: list[Segment] = []
    for raw in text.splitlines():
        m = LINE.match(raw)
        if not m:
            continue
        speaker = "A" if style == "lesson" else m.group(1)
        body = m.group(2)[:SEGMENT_CHARS]
        if out and out[-1].speaker == speaker and len(body) < MIN_SEGMENT_CHARS:
            out[-1].text = f"{out[-1].text} {body}"[:SEGMENT_CHARS]
        else:
            out.append(Segment(speaker=speaker, text=body))  # type: ignore[arg-type]
    return out


async def _get(session: AsyncSession, user_id: uuid.UUID, pid: uuid.UUID) -> Podcast:
    p = await session.get(Podcast, pid)
    if p is None or p.user_id != user_id:
        raise NotFoundError("podcast_not_found", "Podcast not found")
    return p


async def get_podcast(
    session: AsyncSession, user_id: uuid.UUID, pid: uuid.UUID
) -> Podcast:
    return await _get(session, user_id, pid)


async def rename(
    session: AsyncSession, user_id: uuid.UUID, pid: uuid.UUID, title: str
) -> Podcast:
    p = await _get(session, user_id, pid)
    p.title = title
    await session.commit()
    await session.refresh(p)
    return p


async def delete(session: AsyncSession, user_id: uuid.UUID, pid: uuid.UUID) -> None:
    await session.delete(await _get(session, user_id, pid))
    await session.commit()


async def list_podcasts(
    session: AsyncSession, user_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[Podcast], int]:
    total = await session.scalar(
        select(func.count()).select_from(Podcast).where(Podcast.user_id == user_id)
    )
    rows = await session.scalars(
        select(Podcast)
        .where(Podcast.user_id == user_id)
        .order_by(Podcast.created_at.desc(), Podcast.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


def _chunks(notes: list[SourceText], parts: int) -> list[str]:
    """Wrapped notes; each note is cut in `parts` slices, chunk i gets slice i."""
    chunks = []
    for i in range(parts):
        wrapped = []
        for n in notes:
            size = -(-len(n.text) // parts)
            piece = n.text[i * size : (i + 1) * size]
            if piece.strip():
                wrapped.append(wrap_note(n.id, n.title, piece, n.path))
        if wrapped:
            chunks.append("\n\n".join(wrapped))
    return chunks


async def _ask_script(model: ChatModel, system: str, content: str) -> str:
    text = ""
    async for piece in model.stream(system, [{"role": "user", "content": content}], []):
        if isinstance(piece, TextDelta):
            text += piece.text
    return text


def _request(data: GenerateBody, words: int, part: tuple[int, int], notes: str) -> str:
    i, total = part
    lang = {"it": "italiano", "en": "inglese"}.get(data.language or "", "")
    style = (
        "Un solo narratore: usa solo la voce A, battute di 2-4 frasi."
        if data.style == "lesson"
        else "Dialogo tra A (conduttore) e B (ospite), battute alternate."
    )
    where = (
        ""
        if total == 1
        else f"Questa e la parte {i} di {total} del podcast: scrivi solo questa parte. "
        + ("Includi l'introduzione. " if i == 1 else "Niente introduzione. ")
        + ("Chiudi con il riepilogo. " if i == total else "Niente riepilogo finale. ")
    )
    return (
        f"Scrivi circa {words} parole. {style} {where}"
        + (f"Lingua: {lang}. " if lang else "")
        + f"\n\nAppunti:\n\n{notes}"
    )


async def generate(
    session: AsyncSession,
    user_id: uuid.UUID,
    data: GenerateBody,
    model: ChatModel,
    data_dir: Path,
) -> Podcast:
    area = None
    if data.area_folder_id:
        area = await files.get_visible_entry(session, user_id, data.area_folder_id)
        if area.kind != "folder":
            raise NotFoundError("file_not_found", "File or folder not found")
    notes = await files.load_sources(
        session, user_id, data_dir, data.note_ids, max_chars=NOTE_CHARS
    )
    if not notes:
        raise UnprocessableError("no_sources", "There are no md or pdf files to read")
    parts = (
        3
        if data.length == "long" and sum(len(n.text) for n in notes) >= CHUNK_MIN_CHARS
        else 1
    )
    system = PROMPT.read_text(encoding="utf-8").strip()
    chunks = _chunks(notes, parts) or [""]
    segments: list[Segment] = []
    for i, chunk in enumerate(chunks, 1):
        words = WORDS[data.length] // len(chunks)
        reply = await _ask_script(
            model, system, _request(data, words, (i, len(chunks)), chunk)
        )
        segments += parse_script(reply, data.style)
    if len(segments) < MIN_SEGMENTS:
        raise ModelFailedError(
            "generation_failed", "The model did not return a valid script"
        )
    p = Podcast(
        user_id=user_id,
        title=(notes[0].title + (f" (+{len(notes) - 1})" if len(notes) > 1 else ""))[
            :200
        ],
        style=data.style,
        length=data.length,
        language=data.language or detect_language(" ".join(s.text for s in segments)),
        note_ids=[str(n.id) for n in notes],
        segments=[s.model_dump() for s in segments],
        area_folder_id=area.id if area else None,
    )
    session.add(p)
    await session.commit()
    await session.refresh(p)
    return p


async def segment_audio(
    session: AsyncSession,
    user_id: uuid.UUID,
    pid: uuid.UUID,
    index: int,
    tts: Tts | None,
    data_dir: Path,
) -> Path:
    """The mp3 of one segment: made by Polly on first request, then read from disk.

    shortcut: a plain file cache (no DB row with size/sha256), enough because it can
    always be rebuilt from the script; add a row if the files become precious.
    """
    p = await _get(session, user_id, pid)
    if not 0 <= index < len(p.segments):
        raise NotFoundError("segment_not_found", "Segment not found")
    path = data_dir / "podcasts" / str(user_id) / str(pid) / f"{index}.mp3"
    if path.exists():
        return path
    if tts is None:
        raise ServiceUnavailableError("tts_unavailable", "Cloud voices are not set up")
    seg = p.segments[index]
    audio = await asyncio.to_thread(
        tts.synthesize, seg["text"], p.language, seg["speaker"]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(audio)
    tmp.replace(path)
    return path
