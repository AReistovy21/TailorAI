"""Tags the user (or the model) put on a file; folder tags are never stored."""

import uuid

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase


class FileTag(CoreBase):
    __tablename__ = "file_tags"
    __table_args__ = (Index("file_tags_user_tag_idx", "user_id", "tag"),)

    entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("file_entries.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    tag: Mapped[str] = mapped_column(String(30), primary_key=True)
    # "user" (typed) or "auto" (suggested by the model).
    source: Mapped[str] = mapped_column(String(4), default="user")
