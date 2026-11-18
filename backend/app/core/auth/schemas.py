"""API shapes of authentication."""

import uuid
from datetime import datetime

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel, Email


class SignupRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=1, max_length=128)


class UserRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    created_at: datetime
    updated_at: datetime


class CsrfTokenRead(ApiModel):
    """CSRF token to send as X-CSRF-Token on mutating requests."""

    csrf_token: str = Field(min_length=1)
