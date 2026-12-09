"""Podcast scripts; the audio is made by the browser and never stored."""

import uuid

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


class Podcast(Timestamps, CoreBase):
    __tablename__ = "podcasts"
    __table_args__ = (Index("podcasts_user_created_idx", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(200))
    style: Mapped[str] = mapped_column(String(10))
    length: Mapped[str] = mapped_column(String(6))
    language: Mapped[str] = mapped_column(String(2), server_default="it")
    note_ids: Mapped[list[str]] = mapped_column(JSONB)
    segments: Mapped[list[dict[str, str]]] = mapped_column(JSONB)
    area_folder_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("file_entries.id", ondelete="SET NULL"), default=None
    )
