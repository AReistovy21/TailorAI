"""API shapes for authentication log retention and GDPR data subject requests."""

import uuid
from datetime import datetime

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel
from app.suite.api_keys.schemas import ApiKeyRead
from app.suite.users.schemas import UserRead


class AuthLogRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID | None
    email: str
    event: str
    ip_address: str
    created_at: datetime


class AuthLogList(ApiModel):
    items: list[AuthLogRead]
    total: int
    retention_days: int


class PurgeRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    retention_days: int = Field(default=90, ge=1, le=3650)


class PurgeResult(ApiModel):
    deleted_count: int
    retention_days: int


class DataExportRead(ApiModel):
    exported_at: datetime
    account: UserRead
    api_keys: list[ApiKeyRead]
    auth_logs: list[AuthLogRead]
