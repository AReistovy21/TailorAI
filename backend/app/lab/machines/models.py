"""Remote machines the user connected (D6); the agent token is stored hashed."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    Index,
    String,
    UniqueConstraint,
    text,
)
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


class RemoteDownload(Timestamps, LabBase):
    """A model file downloaded on a remote machine (P11.3); the file stays there.

    `size_bytes` and `sha256` are what the agent claims: the server never saw the
    file. Whoever moves or uses it (P11.4) must hash it again.
    """

    __tablename__ = "remote_downloads"
    __table_args__ = (
        UniqueConstraint(
            "machine_id", "job_id", name="remote_downloads_machine_job_unique"
        ),
        Index("remote_downloads_owner_machine_idx", "owner_id", "machine_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column()
    # No foreign key: the record outlives a removed machine, like its files do.
    machine_id: Mapped[uuid.UUID] = mapped_column()
    # A Core job: no foreign key across databases.
    job_id: Mapped[uuid.UUID] = mapped_column()
    repo_id: Mapped[str] = mapped_column(String(200))
    revision: Mapped[str] = mapped_column(String(100))
    # Relative to the agent's models folder, never a host path.
    path_name: Mapped[str] = mapped_column(String(400))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    # Claimed by the agent, unverified by the server (P11.4 re-hashes the file).
    sha256: Mapped[str] = mapped_column(String(64))
