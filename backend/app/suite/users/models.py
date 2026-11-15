"""Minimal Suite users and groups (Suite DB)."""

import uuid

from sqlalchemy import Boolean, Column, ForeignKey, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.suite import SuiteBase, Timestamps, timestamp_columns
from app.suite.roles.models import Role

user_groups = Table(
    "user_groups",
    SuiteBase.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("group_id", ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True),
    *timestamp_columns(),
)


class Group(Timestamps, SuiteBase):
    """A group of users that unlocks module access."""

    __tablename__ = "groups"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    description: Mapped[str | None] = mapped_column(String(255))
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    users: Mapped[list["User"]] = relationship(
        secondary=user_groups, back_populates="groups", order_by="User.email"
    )


class User(Timestamps, SuiteBase):
    """A Suite account with exactly one role."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    totp_secret: Mapped[str | None] = mapped_column(String(64))
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    auth_provider: Mapped[str] = mapped_column(String(20), default="local")
    external_subject: Mapped[str | None] = mapped_column(String(255), index=True)
    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), index=True
    )
    role: Mapped[Role] = relationship()
    groups: Mapped[list[Group]] = relationship(
        secondary=user_groups, back_populates="users"
    )
