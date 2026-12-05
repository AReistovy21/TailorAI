"""Metadata of a model provider instance. The API key lives in the Core database."""

import secrets
import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import Timestamps
from app.db.lab import LabBase


def new_id() -> str:
    # Also the provider_id of the key in the Core table: unique across users.
    return "mp-" + secrets.token_hex(8)


class ModelProvider(Timestamps, LabBase):
    __tablename__ = "model_providers"

    id: Mapped[str] = mapped_column(String(20), primary_key=True, default=new_id)
    # The user lives in the Core database: no foreign key across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    driver: Mapped[str] = mapped_column(String(20))
    label: Mapped[str] = mapped_column(String(100))
    base_url: Mapped[str] = mapped_column(String(300))
    enabled: Mapped[bool] = mapped_column(default=True, server_default=true())
    models: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(
        String(20), default="unknown", server_default="unknown"
    )
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
