"""A user's keys for one cloud provider, encrypted at rest (P11.8b)."""

import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


class ProviderCredentials(Timestamps, CoreBase):
    """One row per user and provider; only the ciphertext of the keys is stored."""

    __tablename__ = "provider_credentials"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    provider_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    ciphertext: Mapped[str] = mapped_column(Text)
