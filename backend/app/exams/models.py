"""Exams, their questions and the answers of the single attempt."""

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


class Exam(Timestamps, CoreBase):
    __tablename__ = "exams"
    __table_args__ = (
        Index("exams_user_created_idx", "user_id", "created_at"),
        Index("exams_user_area_idx", "user_id", "area_folder_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(200))
    # Ids of the source files; kept as a list so deleting a file keeps the exam.
    note_ids: Mapped[list[str]] = mapped_column(JSONB)
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    score: Mapped[float | None] = mapped_column(Float, default=None)
    area_folder_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("file_entries.id", ondelete="SET NULL"), default=None
    )


class ExamQuestion(CoreBase):
    __tablename__ = "exam_questions"
    __table_args__ = (UniqueConstraint("exam_id", "seq"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    exam_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exams.id", ondelete="CASCADE")
    )
    seq: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str] | None] = mapped_column(JSONB, default=None)
    correct_index: Mapped[int | None] = mapped_column(Integer, default=None)
    reference_answer: Mapped[str | None] = mapped_column(Text, default=None)
    # The attempt: filled by submit.
    answer: Mapped[str | None] = mapped_column(Text, default=None)
    score: Mapped[float | None] = mapped_column(Float, default=None)
    feedback: Mapped[str | None] = mapped_column(Text, default=None)
