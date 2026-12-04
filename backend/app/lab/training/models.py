"""Training datasets and runs stored in the Lab database."""

import uuid

from sqlalchemy import Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import Timestamps
from app.db.lab import LabBase


class TrainingDataset(Timestamps, LabBase):
    __tablename__ = "training_datasets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # The user lives in the Core database: no foreign key across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(100))
    format: Mapped[str] = mapped_column(String(20))
    rows: Mapped[int]
    size_bytes: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    # Stored relative to the data dir (never an absolute host path).
    path: Mapped[str] = mapped_column(String(255))


class TrainingRun(Timestamps, LabBase):
    """Metadata and outcome of one LoRA / QLoRA training job."""

    __tablename__ = "training_runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # User and job live in the Core database: no foreign keys across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    job_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    base_model: Mapped[str] = mapped_column(String(300))
    dataset_id: Mapped[uuid.UUID]
    machine_id: Mapped[uuid.UUID]
    method: Mapped[str] = mapped_column(String(20))
    rank: Mapped[int] = mapped_column(Integer)
    alpha: Mapped[int] = mapped_column(Integer)
    learning_rate: Mapped[float] = mapped_column(Float)
    epochs: Mapped[int] = mapped_column(Integer)
    batch_size: Mapped[int] = mapped_column(Integer)
    max_seq_length: Mapped[int] = mapped_column(Integer)
    max_steps: Mapped[int | None] = mapped_column(Integer)
    seed: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    error_code: Mapped[str | None] = mapped_column(String(100))
    message: Mapped[str | None] = mapped_column(String(500))
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    final_loss: Mapped[float | None] = mapped_column(Float)
    adapter_artifact_id: Mapped[uuid.UUID | None]
