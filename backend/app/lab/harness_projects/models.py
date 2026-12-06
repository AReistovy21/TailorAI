"""Harness projects: an isolated sandbox with a work and a control folder."""

import uuid
from typing import Any

from sqlalchemy import JSON, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import Timestamps
from app.db.lab import LabBase


class HarnessProject(Timestamps, LabBase):
    __tablename__ = "harness_projects"
    __table_args__ = (
        Index(
            "harness_projects_owner_name_key",
            "owner_id",
            text("lower(name)"),
            unique=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # The user lives in the Core database: no foreign key across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(100))
    # Checked in the service against inference_profiles (same database, no FK).
    inference_profile_id: Mapped[uuid.UUID | None]
    plugins: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    # A download of the same owner, checked in the service (Core jobs, no FK).
    model_download_id: Mapped[uuid.UUID | None]
    source: Mapped[dict[str, Any] | None] = mapped_column(JSON)
