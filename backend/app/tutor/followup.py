"""Follow-up chat on a finished research report, and "add to report".

The report is user data in the user's files; everything here goes through the files
service as the owner, so owner isolation, modified_by and the sync stay right.
"""

import re
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.models import User
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.files import service as files
from app.files.models import FileEntry
from app.tutor import service
from app.tutor.models import TutorMessage

REPORT_PROMPT_CHARS = 60_000
SOURCES_KEEP = 15_000
MAX_REPORT_BYTES = 500 * 1024
TITLE_CHARS = 80
_CUT = "\n\n[... parte centrale del report omessa ...]\n\n"

_SOURCES = re.compile(r"^#{1,6}[ \t]*Fonti[ \t]*:?[ \t]*$.*\Z", re.M | re.S)
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_BAD_LINK = re.compile(r"\[([^\]]*)\]\((?!https?://|#)[^)]*\)")
_BAD_DEF = re.compile(r"^[ \t]*\[[^\]]+\]:[ \t]*(?!https?://|#).*$", re.M)
_SCRIPT = re.compile(r"<(script|style)\b.*?</\1\s*>", re.I | re.S)
_TAG = re.compile(r"</?[A-Za-z!][^>]*>")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def fit_report(text: str) -> str:
    """The report cut to the prompt budget, keeping the head and the Fonti list."""
    if len(text) <= REPORT_PROMPT_CHARS:
        return text
    found = _SOURCES.search(text)
    tail = found.group()[:SOURCES_KEEP] if found else ""
    end = found.start() if found else len(text)
    head = text[: min(end, REPORT_PROMPT_CHARS - len(tail) - len(_CUT))]
    return head + _CUT + tail


def sanitize(text: str) -> str:
    """No images, raw HTML or non-http links; Markdown http(s) links stay."""
    text = _IMAGE.sub("", text)
    text = _SCRIPT.sub("", text)
    text = _TAG.sub("", text)
    text = _BAD_DEF.sub("", text)
    return _BAD_LINK.sub(r"\1", text)


def section_title(question: str) -> str:
    """The user's question as one plain line of at most TITLE_CHARS characters."""
    plain = _LINK.sub(r"\1", _TAG.sub("", question))
    plain = " ".join(re.sub(r"[*`#>|]", "", plain).split())
    return plain[:TITLE_CHARS].strip() or "Domanda dell'utente"


def _latest_report_id(rows: list[TutorMessage]) -> uuid.UUID | None:
    """The report file of the newest done plan of the chat."""
    for row in reversed(rows):
        plan = row.data.get("plan")
        if plan and plan.get("status") == "done" and plan.get("reportFileId"):
            try:
                return uuid.UUID(plan["reportFileId"])
            except ValueError:
                return None
    return None


async def load_report(
    session: AsyncSession, user_id: uuid.UUID, chat_id: uuid.UUID, data_dir: Path
) -> str | None:
    """None: no finished research (planning turn); "": its report cannot be read."""
    await service.get_chat(session, user_id, chat_id)
    file_id = _latest_report_id(await service.list_messages(session, chat_id))
    if file_id is None:
        return None
    try:
        return fit_report(await files.read_md(session, user_id, data_dir, file_id))
    except (NotFoundError, UnprocessableError):
        return ""


def _question_before(rows: list[TutorMessage], index: int) -> str:
    return next((r.content for r in reversed(rows[:index]) if r.role == "user"), "")


async def append_to_report(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    message_id: uuid.UUID,
    data_dir: Path,
) -> FileEntry:
    """Add a follow-up answer as a last section of the report; once per message."""
    await service.get_chat(session, user_id, chat_id)
    # The lock makes two appends of one user take turns, so none overwrites the other.
    await session.scalar(select(User.id).where(User.id == user_id).with_for_update())
    rows = await service.list_messages(session, chat_id)
    index = next((i for i, r in enumerate(rows) if r.id == message_id), None)
    row = rows[index] if index is not None else None
    if row is None or row.role != "assistant" or not row.data.get("followUp"):
        raise NotFoundError("message_not_found", "Message not found")
    if row.data.get("appended"):
        raise ConflictError("already_appended", "This answer is already in the report")
    file_id = _latest_report_id(rows)
    no_report = ConflictError("no_report", "This chat has no report to add to")
    if file_id is None:
        raise no_report
    try:
        current = await files.read_md(session, user_id, data_dir, file_id)
    except (NotFoundError, UnprocessableError) as error:
        raise no_report from error
    section = (
        f"\n\n---\n\n## Approfondimento · "
        f"{section_title(_question_before(rows, index or 0))}"
        f"\n\n{sanitize(row.content).strip()}\n"
    )
    merged = current.rstrip("\n") + section
    if len(merged.encode()) > MAX_REPORT_BYTES:
        raise ConflictError("report_too_large", "The report is too large to grow")
    row.data = {**row.data, "appended": True}  # same commit as the file write
    return await files.write_md(session, user_id, data_dir, file_id, merged)
