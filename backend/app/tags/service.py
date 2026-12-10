"""Tags of the files of one user: stored (user, auto) and derived from folders."""

import re
import uuid
from pathlib import Path

from sqlalchemy import ColumnElement, and_, delete, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, NotFoundError, UnprocessableError
from app.files import service as files
from app.files.models import FileEntry
from app.tags.models import FileTag
from app.tags.schemas import FileTags, TagItem
from app.tutor.model import ChatModel, TextDelta

PROMPT = (Path(__file__).parent / "prompts" / "suggest.md").read_text(encoding="utf-8")
TEXT_CHARS = 20000  # file text sent to the model
MAX_TAGS = 12
MAX_SUGGESTED = 6
TAGGABLE = ("md", "pdf")
_VALID = re.compile(r"[\w -]{1,30}")
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(.+)$", re.MULTILINE)


class ModelFailedError(DomainError):
    status = 502


def normalize(raw: str) -> str:
    tag = " ".join(raw.split()).lower()
    if not _VALID.fullmatch(tag):
        raise UnprocessableError(
            "invalid_tag", "A tag has 1-30 letters, digits, - or _"
        )
    return tag


def folder_tags(rel_path: str) -> set[str]:
    """Names of the ancestor folders; a name that is not a valid tag is skipped."""
    found: set[str] = set()
    for name in rel_path.split("/")[:-1]:
        try:
            found.add(normalize(name))
        except UnprocessableError:
            continue
    return found


async def tags_for(
    session: AsyncSession, user_id: uuid.UUID, entries: list[FileEntry]
) -> dict[uuid.UUID, list[str]]:
    """Stored plus folder tags of the md and pdf files, in one query."""
    files_ = [e for e in entries if e.kind in TAGGABLE]
    stored: dict[uuid.UUID, set[str]] = {e.id: set() for e in files_}
    if files_:
        rows = await session.execute(
            select(FileTag.entry_id, FileTag.tag).where(
                FileTag.user_id == user_id, FileTag.entry_id.in_(list(stored))
            )
        )
        for entry_id, tag in rows:
            stored[entry_id].add(tag)
    return {e.id: sorted(stored[e.id] | folder_tags(e.rel_path)) for e in files_}


async def tags_of_ids(
    session: AsyncSession, user_id: uuid.UUID, ids: set[uuid.UUID]
) -> dict[uuid.UUID, list[str]]:
    """`tags_for` by file id (the graph keeps ids); ids of other users are skipped."""
    if not ids:
        return {}
    rows = await session.scalars(
        select(FileEntry).where(
            FileEntry.user_id == user_id,
            FileEntry.id.in_(ids),
            files.visible_clause(user_id),
        )
    )
    return await tags_for(session, user_id, list(rows))


def tag_filter(tag: str) -> ColumnElement[bool]:
    """Files having the (already normalised) tag, stored or from a folder name."""
    stored = exists().where(FileTag.entry_id == FileEntry.id, FileTag.tag == tag)
    path = func.regexp_replace(func.lower(FileEntry.rel_path), r"\s+", " ", "g")
    in_folder = or_(
        path.startswith(f"{tag}/", autoescape=True),
        path.contains(f"/{tag}/", autoescape=True),
    )
    return and_(FileEntry.kind.in_(TAGGABLE), or_(stored, in_folder))


async def get_taggable(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID
) -> FileEntry:
    entry = await files.get_entry(session, user_id, entry_id)
    if entry.kind not in TAGGABLE:
        raise NotFoundError("file_not_found", "File not found")
    return entry


async def _result(
    session: AsyncSession, user_id: uuid.UUID, entry: FileEntry
) -> FileTags:
    return FileTags(
        entry_id=entry.id, tags=(await tags_for(session, user_id, [entry]))[entry.id]
    )


async def set_tags(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID, raw: list[str]
) -> FileTags:
    entry = await get_taggable(session, user_id, entry_id)
    wanted = {normalize(t) for t in raw} - folder_tags(entry.rel_path)
    await session.execute(delete(FileTag).where(FileTag.entry_id == entry.id))
    session.add_all(
        FileTag(entry_id=entry.id, user_id=user_id, tag=t, source="user")
        for t in wanted
    )
    await session.commit()
    return await _result(session, user_id, entry)


async def list_tags(session: AsyncSession, user_id: uuid.UUID) -> list[TagItem]:
    entries = await session.scalars(
        select(FileEntry).where(
            FileEntry.user_id == user_id,
            FileEntry.kind.in_(TAGGABLE),
            files.visible_clause(user_id),
        )
    )
    owners: dict[str, set[uuid.UUID]] = {}
    sources: dict[str, str] = {}
    for e in entries:
        for tag in folder_tags(e.rel_path):
            owners.setdefault(tag, set()).add(e.id)
            sources.setdefault(tag, "folder")
    rows = await session.execute(
        select(FileTag.entry_id, FileTag.tag, FileTag.source)
        .join(FileEntry, FileEntry.id == FileTag.entry_id)
        .where(FileTag.user_id == user_id, files.visible_clause(user_id))
    )
    for entry_id, tag, source in rows:
        owners.setdefault(tag, set()).add(entry_id)
        if source == "user" or sources.get(tag) in (None, "folder"):
            sources[tag] = source
    ordered = sorted(owners, key=lambda t: (-len(owners[t]), t))
    return [
        TagItem(tag=t, count=len(owners[t]), source=sources[t])  # type: ignore[arg-type]  # one of the three literals
        for t in ordered
    ]


def _parse(reply: str) -> list[str]:
    found: dict[str, None] = {}
    for line in _BULLET.findall(reply):
        # Models decorate: `- **tag**`, "1. tag", "- `tag`", "- tag, other".
        for part in re.sub(r"[`*#]", "", line).split(","):
            try:
                found[normalize(part)] = None
            except UnprocessableError:
                continue
    return list(found)[:MAX_SUGGESTED]


async def suggest(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    entry_id: uuid.UUID,
    model: ChatModel,
) -> FileTags:
    entry = await get_taggable(session, user_id, entry_id)
    source = await files.load_sources(
        session, user_id, data_dir, [entry.id], max_chars=TEXT_CHARS
    )
    if not source or not source[0].text.strip():
        raise UnprocessableError("no_text", "The file has no text to read")
    content = f'<note id="{entry.id}">\n{source[0].text}\n</note>'
    reply = ""
    async for piece in model.stream(PROMPT, [{"role": "user", "content": content}], []):
        if isinstance(piece, TextDelta):
            reply += piece.text
    suggested = _parse(reply)
    if not suggested:
        raise ModelFailedError("suggestion_failed", "The model returned no tags")
    have = set(
        await session.scalars(select(FileTag.tag).where(FileTag.entry_id == entry.id))
    )
    room = MAX_TAGS - len(have)
    fresh = [
        t for t in suggested if t not in have and t not in folder_tags(entry.rel_path)
    ]
    session.add_all(
        FileTag(entry_id=entry.id, user_id=user_id, tag=t, source="auto")
        for t in fresh[: max(room, 0)]
    )
    await session.commit()
    return await _result(session, user_id, entry)
