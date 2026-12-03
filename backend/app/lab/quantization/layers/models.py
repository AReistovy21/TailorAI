"""Layer contribution analyses: per-layer cosine deltas stored as JSON in Lab DB."""

import uuid

from sqlalchemy import JSON, CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import Timestamps
from app.db.lab import LabBase


class LayerAnalysis(Timestamps, LabBase):
    __tablename__ = "layer_analyses"
    __table_args__ = (
        CheckConstraint("tokens >= 0", name="layer_analyses_tokens_non_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # The user lives in the Core database: no foreign key across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    artifact_id: Mapped[uuid.UUID] = mapped_column(index=True)
    calibration_set_id: Mapped[uuid.UUID]
    tokens: Mapped[int]
    layers: Mapped[list[dict[str, object]]] = mapped_column(JSON)
    config_hash: Mapped[str] = mapped_column(String(64))
