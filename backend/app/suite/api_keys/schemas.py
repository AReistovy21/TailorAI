"""API shapes of Suite API keys."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import ConfigDict, Field, StringConstraints

from app.core.schemas import ApiModel

KeyName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)
]


class ApiKeyCreate(ApiModel):
    model_config = ConfigDict(extra="forbid")

    name: KeyName
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)


class ApiKeyRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    key_prefix: str
    expires_at: datetime | None
    revoked_at: datetime | None
    last_used_at: datetime | None
    created_at: datetime


class ApiKeyCreated(ApiKeyRead):
    raw_key: str


class ApiKeyList(ApiModel):
    items: list[ApiKeyRead]
    total: int
