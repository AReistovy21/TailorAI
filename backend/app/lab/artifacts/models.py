"""Quantized artifacts: metadata only, the file lives under the data directory."""

import uuid

from sqlalchemy import BigInteger, CheckConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import Timestamps
from app.db.lab import LabBase


class Artifact(Timestamps, LabBase):
    __tablename__ = "artifacts"
    __table_args__ = (
        UniqueConstraint("owner_id", "sha256"),
        CheckConstraint("size_bytes >= 0", name="size_non_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # The user lives in the Core database: no foreign key across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    source_model: Mapped[str] = mapped_column(String(300))
    method: Mapped[str] = mapped_column(String(50))
    format: Mapped[str] = mapped_column(String(50))
    recipe_hash: Mapped[str] = mapped_column(String(64), index=True)
    path: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))  # of the manifest, for a folder
    is_folder: Mapped[bool] = mapped_column(default=False, server_default="false")
