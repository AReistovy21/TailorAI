"""Sharing files with other users by email: grants (r, w, rw) and pending invites.

A grant never copies the file: the grantee reads and writes the owner's file.
A shared folder covers everything under it (path prefix). The tutor, RAG and
search are not changed: shared files show only in the sharing endpoints.
"""

import asyncio
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.auth.models import User
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.mail import Mailer
from app.files import service
from app.files.models import FileEntry, FileInvite, FileShare

logger = logging.getLogger(__name__)

PERMS = ("r", "w", "rw")
INVITE_DAYS = 7
MAX_PENDING_INVITES = 50  # per owner, so the endpoint cannot be used to spam mail


def display_name(email: str) -> str:
    """The email local part: other users never see a full address."""
    return email.split("@", 1)[0]


@dataclass(frozen=True)
class UserName:
    id: uuid.UUID
    name: str


async def names_of(
    session: AsyncSession, ids: set[uuid.UUID | None]
) -> dict[uuid.UUID, UserName]:
    """Display names of these users, in one query."""
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    rows = await session.execute(select(User.id, User.email).where(User.id.in_(wanted)))
    return {i: UserName(i, display_name(email)) for i, email in rows}


async def _user_by_email(session: AsyncSession, email: str) -> User | None:
    return await session.scalar(
        select(User).where(
            func.lower(User.email) == email, User.email_verified_at.is_not(None)
        )
    )


def _send_invite(mailer: Mailer, to: str, owner_email: str, base_url: str) -> None:
    body = (
        f"{display_name(owner_email)} shared a file with you.\n"
        f"Sign up with this email address to open it: {base_url}/signup\n"
        f"The invitation expires in {INVITE_DAYS} days."
    )
    try:
        mailer.send(to, "A file was shared with you", body)
    except OSError as error:
        # The answer must not depend on the account, so a mail outage is only logged.
        logger.warning("Share invite email failed: %s", type(error).__name__)


async def share(
    session: AsyncSession,
    mailer: Mailer,
    base_url: str,
    owner_id: uuid.UUID,
    entry_id: uuid.UUID,
    email: str,
    perm: str,
) -> None:
    """Grant `perm` to the account with this email, or invite the email to sign up."""
    if perm not in PERMS:
        raise UnprocessableError("invalid_perm", "perm must be r, w or rw")
    entry = await service.get_visible_entry(session, owner_id, entry_id)
    email = email.strip().lower()
    target = await _user_by_email(session, email)
    if target is not None:
        if target.id == owner_id:
            raise UnprocessableError(
                "cannot_share_with_self", "You already own this file"
            )
        await _upsert_share(session, entry.id, owner_id, target.id, perm)
        await session.commit()
        return
    owner = await session.get(User, owner_id)
    if owner is None or owner.email.lower() == email:
        raise UnprocessableError("cannot_share_with_self", "You already own this file")
    invite = await session.scalar(
        select(FileInvite).where(
            FileInvite.entry_id == entry.id, FileInvite.email == email
        )
    )
    if invite is not None:  # a second click changes the permission, no second mail
        invite.perm = perm
        await session.commit()
        return
    pending = await session.scalar(
        select(func.count())
        .select_from(FileInvite)
        .where(FileInvite.owner_id == owner_id)
    )
    if (pending or 0) >= MAX_PENDING_INVITES:
        raise ConflictError("too_many_invites", "Too many pending invitations")
    session.add(
        FileInvite(
            entry_id=entry.id,
            owner_id=owner_id,
            email=email,
            perm=perm,
            token=secrets.token_urlsafe(32),
            expires_at=datetime.now(UTC) + timedelta(days=INVITE_DAYS),
        )
    )
    await session.commit()
    await asyncio.to_thread(_send_invite, mailer, email, owner.email, base_url)


async def _upsert_share(
    session: AsyncSession,
    entry_id: uuid.UUID,
    owner_id: uuid.UUID,
    grantee_id: uuid.UUID,
    perm: str,
) -> None:
    existing = await session.scalar(
        select(FileShare).where(
            FileShare.entry_id == entry_id, FileShare.grantee_id == grantee_id
        )
    )
    if existing is not None:
        existing.perm = perm
        return
    session.add(
        FileShare(
            entry_id=entry_id, owner_id=owner_id, grantee_id=grantee_id, perm=perm
        )
    )


async def convert_invites(session: AsyncSession, user: User) -> None:
    """Turn the pending invites of a just-verified email into shares; caller commits."""
    email = user.email.lower()
    invites = (
        await session.scalars(select(FileInvite).where(FileInvite.email == email))
    ).all()
    now = datetime.now(UTC)
    for invite in invites:
        if invite.expires_at > now and invite.owner_id != user.id:
            await _upsert_share(
                session, invite.entry_id, invite.owner_id, user.id, invite.perm
            )
    await session.execute(delete(FileInvite).where(FileInvite.email == email))


@dataclass(frozen=True)
class ShareItem:
    id: uuid.UUID
    email: str
    name: str | None
    perm: str
    pending: bool


async def list_shares(
    session: AsyncSession, owner_id: uuid.UUID, entry_id: uuid.UUID
) -> list[ShareItem]:
    """Grantees and pending invites of an entry the owner owns."""
    await service.get_entry(session, owner_id, entry_id)
    granted = await session.execute(
        select(FileShare.id, User.email, FileShare.perm)
        .join(User, User.id == FileShare.grantee_id)
        .where(FileShare.entry_id == entry_id, FileShare.owner_id == owner_id)
        .order_by(FileShare.created_at)
    )
    items = [
        ShareItem(i, email, display_name(email), perm, False)
        for i, email, perm in granted
    ]
    invited = await session.execute(
        select(FileInvite.id, FileInvite.email, FileInvite.perm)
        .where(FileInvite.entry_id == entry_id, FileInvite.owner_id == owner_id)
        .order_by(FileInvite.created_at)
    )
    items += [ShareItem(i, email, None, perm, True) for i, email, perm in invited]
    return items


async def unshare(
    session: AsyncSession,
    owner_id: uuid.UUID,
    entry_id: uuid.UUID,
    share_id: uuid.UUID,
) -> None:
    """Revoke a grant, or cancel a pending invite, by its id."""
    await service.get_entry(session, owner_id, entry_id)
    for model in (FileShare, FileInvite):
        row = await session.scalar(
            select(model).where(
                model.id == share_id,
                model.entry_id == entry_id,
                model.owner_id == owner_id,
            )
        )
        if row is not None:
            await session.delete(row)
            await session.commit()
            return
    raise NotFoundError("share_not_found", "Share not found")


@dataclass(frozen=True)
class SharedEntry:
    entry: FileEntry
    owner: str
    perm: str


async def list_shared_with_me(
    session: AsyncSession, grantee_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[SharedEntry], int]:
    """Entries shared with this user directly (a folder covers what is under it)."""
    where = (FileShare.grantee_id == grantee_id,)
    total = await session.scalar(
        select(func.count())
        .select_from(FileShare)
        .join(FileEntry, FileEntry.id == FileShare.entry_id)
        .where(*where)
    )
    rows = await session.execute(
        select(FileEntry, User.email, FileShare.perm)
        .join(FileShare, FileShare.entry_id == FileEntry.id)
        .join(User, User.id == FileEntry.user_id)
        .where(*where)
        .order_by(FileShare.created_at.desc(), FileShare.id)
        .limit(limit)
        .offset(offset)
    )
    return [SharedEntry(e, display_name(m), p) for e, m, p in rows], total or 0


async def _grant(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID
) -> tuple[FileEntry, str] | None:
    target = await session.get(FileEntry, entry_id)
    if target is None or target.user_id == user_id:
        return None
    if await service.hidden_ids(session, target.user_id, [target.id]):
        return None
    ancestor = aliased(FileEntry)
    perms = await session.scalars(
        select(FileShare.perm)
        .join(ancestor, ancestor.id == FileShare.entry_id)
        .where(
            FileShare.grantee_id == user_id,
            ancestor.user_id == target.user_id,
            or_(
                ancestor.id == target.id,
                and_(
                    ancestor.kind == "folder",
                    func.starts_with(target.rel_path, ancestor.rel_path + "/"),
                ),
            ),
        )
    )
    letters = "".join(perms.all())
    if not letters:
        return None
    return target, ("rw" if "r" in letters and "w" in letters else letters[0])


async def access_for(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID
) -> str | None:
    """'r', 'w' or 'rw' when the user may use this entry through a share, else None."""
    grant = await _grant(session, user_id, entry_id)
    return None if grant is None else grant[1]


async def _shared_entry(
    session: AsyncSession, user_id: uuid.UUID, entry_id: uuid.UUID, letter: str
) -> FileEntry:
    grant = await _grant(session, user_id, entry_id)
    if grant is None or letter not in grant[1]:
        raise NotFoundError("file_not_found", "File or folder not found")
    return grant[0]


async def read_shared(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, entry_id: uuid.UUID
) -> str:
    entry = await _shared_entry(session, user_id, entry_id, "r")
    return await service.read_md(session, entry.user_id, data_dir, entry.id)


async def write_shared(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    entry_id: uuid.UUID,
    content: str,
) -> FileEntry:
    entry = await _shared_entry(session, user_id, entry_id, "w")
    return await service.write_md(
        session, entry.user_id, data_dir, entry.id, content, modified_by=user_id
    )
