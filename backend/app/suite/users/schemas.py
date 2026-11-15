"""API shapes of Suite users."""

import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.core.schemas import ApiModel, Email
from app.suite.users.models import User


def _unique(values: list[str]) -> list[str]:
    if len(set(values)) != len(values):
        raise ValueError("Groups must be unique")
    return values


Name = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", min_length=2, max_length=50)
]


class AdminCreate(ApiModel):
    """Input of `flask create-admin`."""

    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=8, max_length=128)


class UserCreate(ApiModel):
    """Admin-created Suite user."""

    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=8, max_length=128)
    role: Name
    groups: Annotated[list[Name], AfterValidator(_unique)] = Field(default_factory=list)
    is_active: bool = True


class UserUpdate(ApiModel):
    """Partial update; only the fields sent are applied."""

    model_config = ConfigDict(extra="forbid")

    role: Name | None = None
    groups: Annotated[list[Name], AfterValidator(_unique)] | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def _check_fields(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Send at least one field")
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class UserRead(ApiModel):
    id: uuid.UUID
    email: str
    role: str
    groups: list[str]
    permissions: list[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_user(cls, user: User) -> "UserRead":
        """Build from a user loaded with role permissions and groups."""
        return cls(
            id=user.id,
            email=user.email,
            role=user.role.name,
            groups=sorted(group.name for group in user.groups),
            permissions=[permission.name for permission in user.role.permissions],
            is_active=user.is_active,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )


class UserList(ApiModel):
    items: list[UserRead]
    total: int
