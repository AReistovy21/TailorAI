"""Plugins a user installed and the secrets they need (encrypted at rest)."""

import uuid
from typing import Any

from sqlalchemy import JSON, ForeignKeyConstraint, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import Timestamps
from app.db.lab import LabBase


class HarnessPlugin(Timestamps, LabBase):
    __tablename__ = "harness_plugins"
    __table_args__ = (UniqueConstraint("owner_id", "plugin_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # The user lives in the Core database: no foreign key across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    plugin_id: Mapped[str] = mapped_column(String(100))
    manifest: Mapped[dict[str, Any]] = mapped_column(JSON)
    command: Mapped[list[str]] = mapped_column(JSON)


class HarnessPluginSecret(Timestamps, LabBase):
    __tablename__ = "harness_plugin_secrets"
    __table_args__ = (
        UniqueConstraint("owner_id", "plugin_id", "name"),
        ForeignKeyConstraint(
            ["owner_id", "plugin_id"],
            ["harness_plugins.owner_id", "harness_plugins.plugin_id"],
            ondelete="CASCADE",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID]
    plugin_id: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(100))
    ciphertext: Mapped[str] = mapped_column(Text)
