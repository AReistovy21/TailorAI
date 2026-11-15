"""API shapes of roles and permissions."""

import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    ConfigDict,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.schemas import ApiModel


def _unique(values: list[str]) -> list[str]:
    if len(set(values)) != len(values):
        raise ValueError("Permissions must be unique")
    return values


PermissionName = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$")
]
RoleName = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", min_length=2, max_length=50)
]
Description = Annotated[str, StringConstraints(max_length=255)] | None
PermissionNames = Annotated[list[PermissionName], AfterValidator(_unique)]


class PermissionRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None


class PermissionList(ApiModel):
    items: list[PermissionRead]
    total: int


class RoleCreate(ApiModel):
    model_config = ConfigDict(extra="forbid")

    name: RoleName
    description: Description = None
    permissions: PermissionNames


class RoleUpdate(ApiModel):
    """Partial update; only the fields sent are applied."""

    model_config = ConfigDict(extra="forbid")

    name: RoleName | None = None
    description: Description = None
    permissions: PermissionNames | None = None

    @model_validator(mode="after")
    def _check_fields(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Send at least one field")
        for field in ("name", "permissions"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class RoleRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    is_system: bool
    permissions: list[str]
    created_at: datetime
    updated_at: datetime

    @field_validator("permissions", mode="before")
    @classmethod
    def _permission_names(cls, value: object) -> object:
        if isinstance(value, list):
            return [getattr(item, "name", item) for item in value]
        return value


class RoleList(ApiModel):
    items: list[RoleRead]
    total: int
