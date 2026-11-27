"""Quantization runs: the recipe of each job, whose status lives in the Core job."""

import uuid

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import Timestamps
from app.db.lab import LabBase


class QuantizationRun(Timestamps, LabBase):
    __tablename__ = "quantization_runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # User and job live in the Core database: no foreign keys across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    job_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    source_model: Mapped[str] = mapped_column(String(300))
    method: Mapped[str] = mapped_column(String(50))
    format: Mapped[str] = mapped_column(String(50))
    engine: Mapped[str] = mapped_column(String(100))
    calibration_dataset: Mapped[str | None] = mapped_column(String(300))
    recipe_hash: Mapped[str] = mapped_column(String(64))
    machine_id: Mapped[uuid.UUID]
