"""A note of a user, kept as Markdown."""

import uuid

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


class Note(Timestamps, CoreBase):
    __tablename__ = "notes"
    __table_args__ = (Index("notes_user_updated_idx", "user_id", "updated_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text, default="")
    # Where it came from: manual, upload, samsung or drive.
    source_kind: Mapped[str] = mapped_column(String(20), default="manual")
    # File name or Drive file id; lets a re-import update the same note.
    source_ref: Mapped[str | None] = mapped_column(String(500), default=None)
