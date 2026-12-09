"""Folders and files of a user; the bytes live on disk, the row keeps the facts."""

import uuid

from sqlalchemy import BigInteger, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


class FileEntry(Timestamps, CoreBase):
    __tablename__ = "file_entries"
    __table_args__ = (
        Index("file_entries_user_path_idx", "user_id", "rel_path", unique=True),
        Index("file_entries_parent_idx", "user_id", "parent_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("file_entries.id", ondelete="CASCADE"), default=None
    )
    name: Mapped[str] = mapped_column(String(100))
    # Posix path under the user's root, e.g. "Course/week1.md".
    rel_path: Mapped[str] = mapped_column(String(2000))
    # folder, md, pdf or image.
    kind: Mapped[str] = mapped_column(String(10))
    size: Mapped[int | None] = mapped_column(BigInteger, default=None)
    sha256: Mapped[str | None] = mapped_column(String(64), default=None)
    # Text layer of a PDF (empty without one), searchable later.
    doc_text: Mapped[str | None] = mapped_column(Text, default=None)
