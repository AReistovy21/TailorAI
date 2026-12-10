"""Email to the people who can see a file when somebody else edits it."""

import asyncio
import logging
import time
import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.auth.models import User
from app.core.mail import Mailer
from app.files.models import FileEntry, FileShare
from app.files.sharing import display_name

logger = logging.getLogger(__name__)

# An editor saves every few seconds: one mail per file and person.
THROTTLE_SECONDS = 600
PREVIEW_LINES = 8
PREVIEW_LINE_CHARS = 200
# shortcut: in this process memory (one backend process); Redis if more workers.
_last_sent: dict[tuple[uuid.UUID, uuid.UUID], float] = {}


def added_preview(old: str, new: str) -> str:
    """The non-empty lines of `new` that were not in `old`, cut to a short preview."""
    before = set(old.splitlines())
    added = [
        line.strip() for line in new.splitlines() if line.strip() and line not in before
    ]
    shown = [line[:PREVIEW_LINE_CHARS] for line in added[:PREVIEW_LINES]]
    if len(added) > PREVIEW_LINES:
        shown.append(f"… (+{len(added) - PREVIEW_LINES})")
    return "\n".join(f"+ {line}" for line in shown)


async def _recipients(
    session: AsyncSession, entry: FileEntry, editor_id: uuid.UUID
) -> list[User]:
    """The owner and everybody shared on the file or a folder above, not the editor."""
    ancestor = aliased(FileEntry)
    grantees = (
        select(FileShare.grantee_id)
        .join(ancestor, ancestor.id == FileShare.entry_id)
        .where(
            ancestor.user_id == entry.user_id,
            or_(
                ancestor.id == entry.id,
                and_(
                    ancestor.kind == "folder",
                    func.starts_with(entry.rel_path, ancestor.rel_path + "/"),
                ),
            ),
        )
    )
    rows = await session.scalars(
        select(User).where(
            or_(User.id == entry.user_id, User.id.in_(grantees)), User.id != editor_id
        )
    )
    return list(rows)


def _send(mailer: Mailer, to: str, subject: str, body: str) -> None:
    try:
        mailer.send(to, subject, body)
    except OSError as error:
        logger.warning("File change email failed: %s", type(error).__name__)


async def notify_change(
    session: AsyncSession,
    mailer: Mailer,
    base_url: str,
    entry: FileEntry,
    editor_id: uuid.UUID,
    old: str,
    new: str,
) -> None:
    """Tell the others with access who edited the file, when, and what was added."""
    if old == new:
        return
    editor = await session.get(User, editor_id)
    if editor is None:
        return
    who = display_name(editor.email)
    when = datetime.now(UTC).strftime("%d/%m/%Y %H:%M UTC")
    preview = added_preview(old, new)
    now = time.monotonic()
    for user in await _recipients(session, entry, editor_id):
        key = (entry.id, user.id)
        if now - _last_sent.get(key, -THROTTLE_SECONDS) < THROTTLE_SECONDS:
            continue
        _last_sent[key] = now
        body = f'{who} edited "{entry.name}" on {when}.\n'
        if preview:
            body += f"\nAdded:\n{preview}\n"
        body += f"\nOpen it: {base_url}/files\n"
        await asyncio.to_thread(
            _send, mailer, user.email, f"{who} edited {entry.name}", body
        )
