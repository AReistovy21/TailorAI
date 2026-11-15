"""API shapes of Suite groups and group members."""

import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import ConfigDict, StringConstraints, field_validator, model_validator

from app.core.schemas import ApiModel

GroupName = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", min_length=2, max_length=50)
]
Description = Annotated[str, StringConstraints(max_length=255)] | None


class GroupCreate(ApiModel):
    model_config = ConfigDict(extra="forbid")

    name: GroupName
    description: Description = None


class GroupUpdate(ApiModel):
    """Partial update; only the fields sent are applied."""

    model_config = ConfigDict(extra="forbid")

    name: GroupName | None = None
    description: Description = None

    @model_validator(mode="after")
    def _check_fields(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Send at least one field")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        return self


class GroupMemberAdd(ApiModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID


class GroupMemberRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: str
    is_active: bool

    @field_validator("role", mode="before")
    @classmethod
    def _role_name(cls, value: object) -> object:
        return getattr(value, "name", value)


class GroupRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    is_system: bool
    member_count: int
    created_at: datetime
    updated_at: datetime


class GroupDetailRead(GroupRead):
    members: list[GroupMemberRead]


class GroupList(ApiModel):
    items: list[GroupRead]
    total: int
