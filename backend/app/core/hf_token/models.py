"""The user's encrypted Hugging Face token."""

import uuid

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


class UserHfToken(Timestamps, CoreBase):
    """One token per user; only the ciphertext is stored."""

    __tablename__ = "user_hf_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    ciphertext: Mapped[str] = mapped_column(Text)
