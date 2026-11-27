"""Quantization runs: the recipe of each job, whose status lives in the Core job."""

import uuid

from sqlalchemy import BigInteger, CheckConstraint, String, UniqueConstraint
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


class ImatrixEntry(Timestamps, LabBase):
    """A cached importance matrix; no owner: it depends only on weights and data."""

    __tablename__ = "imatrix_cache"
    __table_args__ = (
        UniqueConstraint("source_model", "dataset_hash", "source_fingerprint"),
        CheckConstraint("size_bytes >= 0", name="size_non_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_model: Mapped[str] = mapped_column(String(300))
    dataset_hash: Mapped[str] = mapped_column(String(64))
    source_fingerprint: Mapped[str] = mapped_column(String(64))
    path: Mapped[str] = mapped_column(String(500))  # relative to the data dir, posix
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
