"""Flashcards with their spaced-repetition state."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


class Flashcard(Timestamps, CoreBase):
    __tablename__ = "flashcards"
    __table_args__ = (
        Index("flashcards_user_due_idx", "user_id", "due_at"),
        Index("flashcards_user_area_idx", "user_id", "area_folder_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    area_folder_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("file_entries.id", ondelete="SET NULL"), default=None
    )
    source_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("file_entries.id", ondelete="SET NULL"), default=None
    )
    front: Mapped[str] = mapped_column(String(500))
    back: Mapped[str] = mapped_column(Text)
    due_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    interval_days: Mapped[int] = mapped_column(Integer, default=0)
    ease: Mapped[float] = mapped_column(Float, default=2.5)
    reps: Mapped[int] = mapped_column(Integer, default=0)
