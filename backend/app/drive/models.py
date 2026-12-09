"""Which Drive folder a user syncs, and which Drive file became which entry."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase


class DriveSync(CoreBase):
    __tablename__ = "drive_sync"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    drive_folder_id: Mapped[str] = mapped_column(String(100))
    drive_folder_name: Mapped[str] = mapped_column(String(500))
    target_folder_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("file_entries.id", ondelete="SET NULL"), default=None
    )
    last_sync_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )


class DriveFile(CoreBase):
    __tablename__ = "drive_files"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    drive_file_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("file_entries.id", ondelete="CASCADE")
    )
    # md5 of a binary file, modified time of a Google Doc: what "unchanged" means.
    fingerprint: Mapped[str | None] = mapped_column(String(100), default=None)
