"""Saved inference profiles: engine, runtime options and sampling."""

import uuid

from sqlalchemy import CheckConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import Timestamps
from app.db.lab import LabBase


class InferenceProfile(Timestamps, LabBase):
    __tablename__ = "inference_profiles"
    __table_args__ = (
        UniqueConstraint("owner_id", "name", name="inference_profiles_owner_name_key"),
        CheckConstraint("context_size >= 1", name="context_size_positive"),
        CheckConstraint(
            "temperature >= 0 AND temperature <= 2", name="temperature_range"
        ),
        CheckConstraint("top_p >= 0 AND top_p <= 1", name="top_p_range"),
        CheckConstraint("top_k >= 0", name="top_k_non_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # The user lives in the Core database: no foreign key across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(100))
    engine: Mapped[str] = mapped_column(String(100))
    kv_cache_type: Mapped[str | None] = mapped_column(String(50))
    cuda_graphs: Mapped[bool] = mapped_column(default=False, server_default="false")
    context_size: Mapped[int | None]
    temperature: Mapped[float | None]
    top_p: Mapped[float | None]
    top_k: Mapped[int | None]
