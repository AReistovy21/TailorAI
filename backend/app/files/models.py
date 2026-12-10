"""Folders and files of a user; the bytes live on disk, the row keeps the facts."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.engine.default import DefaultExecutionContext
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


def _owner_on_insert(context: DefaultExecutionContext) -> uuid.UUID:
    """A new entry is created and last modified by its owner (every creator is one)."""
    # shortcut: SQLAlchemy ships no types for this call.
    owner: uuid.UUID = context.get_current_parameters()["user_id"]  # type: ignore[no-untyped-call]
    return owner


class FileEntry(Timestamps, CoreBase):
    __tablename__ = "file_entries"
    __table_args__ = (
        Index("file_entries_user_path_idx", "user_id", "rel_path", unique=True),
        Index("file_entries_parent_idx", "user_id", "parent_id"),
        Index(
            "file_entries_hidden_folder_idx",
            "user_id",
            postgresql_where=text("hidden AND kind = 'folder'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("file_entries.id", ondelete="CASCADE"), default=None
    )
    # Who added it and who wrote it last (a grantee with write access can).
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=_owner_on_insert
    )
    modified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=_owner_on_insert
    )
    name: Mapped[str] = mapped_column(String(100))
    # Posix path under the user's root, e.g. "Course/week1.md".
    rel_path: Mapped[str] = mapped_column(String(2000))
    # folder, md, pdf or image.
    kind: Mapped[str] = mapped_column(String(10))
    size: Mapped[int | None] = mapped_column(BigInteger, default=None)
    sha256: Mapped[str | None] = mapped_column(String(64), default=None)
    # Hidden from the tutor, graph, exams and search; a folder hides what is in it.
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # Text layer of a PDF (empty without one), searchable later.
    doc_text: Mapped[str | None] = mapped_column(Text, default=None)


class FileShare(CoreBase):
    """A grant of read (r), write (w) or both (rw) on an entry to another user."""

    __tablename__ = "file_share"
    __table_args__ = (
        UniqueConstraint(
            "entry_id", "grantee_id", name="file_share_entry_grantee_unique"
        ),
        CheckConstraint("perm in ('r', 'w', 'rw')", name="file_share_perm_check"),
        Index("file_share_grantee_idx", "grantee_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("file_entries.id", ondelete="CASCADE")
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    grantee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    perm: Mapped[str] = mapped_column(String(2))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class FileInvite(CoreBase):
    """A share waiting for its email to sign up; becomes a FileShare when verified."""

    __tablename__ = "file_invite"
    __table_args__ = (
        UniqueConstraint("entry_id", "email", name="file_invite_entry_email_unique"),
        CheckConstraint("perm in ('r', 'w', 'rw')", name="file_invite_perm_check"),
        Index("file_invite_email_idx", "email"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("file_entries.id", ondelete="CASCADE")
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    # Lowercased.
    email: Mapped[str] = mapped_column(String(320))
    perm: Mapped[str] = mapped_column(String(2))
    token: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
