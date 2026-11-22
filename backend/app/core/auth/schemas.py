"""API shapes of authentication."""

import uuid
from datetime import datetime

from pydantic import ConfigDict, Field, field_validator

from app.core.schemas import ApiModel, Email


class SignupRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def _check_policy(cls, value: str) -> str:
        if not any(c.isupper() for c in value):
            raise ValueError("Password needs at least one uppercase letter")
        if not any(not c.isalnum() and not c.isspace() for c in value):
            raise ValueError("Password needs at least one special character")
        return value


class LoginRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=1, max_length=128)


class VerifyEmailRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    code: str = Field(pattern=r"^\d{6}$")


class ResendCodeRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email


class SignupPendingRead(ApiModel):
    """Sign-up accepted: the account waits for the emailed code."""

    email: str
    verification_required: bool = True


class UserRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    created_at: datetime
    updated_at: datetime


class CsrfTokenRead(ApiModel):
    """CSRF token to send as X-CSRF-Token on mutating requests."""

    csrf_token: str = Field(min_length=1)
