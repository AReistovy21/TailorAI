"""Study areas (folders with a programme), calendar events and study sessions."""

import datetime as dt
import uuid

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


class StudyArea(Timestamps, CoreBase):
    __tablename__ = "study_areas"
    __table_args__ = (
        Index("study_areas_user_folder_idx", "user_id", "folder_id", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    # The folder going away takes the area with it.
    folder_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("file_entries.id", ondelete="CASCADE")
    )
    program_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("file_entries.id", ondelete="SET NULL"), default=None
    )


class StudyEvent(Timestamps, CoreBase):
    __tablename__ = "study_events"
    __table_args__ = (Index("study_events_user_date_idx", "user_id", "date"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(120))
    date: Mapped[dt.date] = mapped_column(Date)
    time: Mapped[str | None] = mapped_column(String(5), default=None)  # HH:MM
    area_folder_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("file_entries.id", ondelete="SET NULL"), default=None
    )
    note: Mapped[str | None] = mapped_column(Text, default=None)
    google_event_id: Mapped[str | None] = mapped_column(String(200), default=None)


class StudySession(CoreBase):
    __tablename__ = "study_sessions"
    __table_args__ = (
        Index("study_sessions_user_started_idx", "user_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    area_folder_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("file_entries.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String(10))  # tutor, exam or manual
    ref_id: Mapped[str | None] = mapped_column(String(100), default=None)
    label: Mapped[str | None] = mapped_column(String(120), default=None)
    started_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
