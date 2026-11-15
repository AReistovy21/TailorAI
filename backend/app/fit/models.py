"""Tailor-Fit user model."""

import uuid

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.suite import SuiteBase, Timestamps


class FitUser(Timestamps, SuiteBase):
    """A Tailor-Fit single-user account, separate from Suite accounts."""

    __tablename__ = "fit_users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
