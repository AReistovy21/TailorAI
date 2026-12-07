"""Remote machines the user connected (D6); the agent token is stored hashed."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import Timestamps
from app.db.lab import LabBase


class RemoteMachine(Timestamps, LabBase):
    __tablename__ = "remote_machines"
    __table_args__ = (
        Index(
            "remote_machines_owner_name_key",
            "owner_id",
            text("lower(name)"),
            unique=True,
        ),
        # the agent finds its machine by the hash of its token (P11.2)
        Index("remote_machines_token_hash_key", "token_hash", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # The user lives in the Core database: no foreign key across databases.
    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(100))
    token_hash: Mapped[str] = mapped_column(String(64))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hardware: Mapped[dict[str, Any] | None] = mapped_column(JSON)
