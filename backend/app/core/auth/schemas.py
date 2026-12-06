"""API shapes of authentication."""

import uuid
from datetime import datetime

from pydantic import ConfigDict, Field, field_validator

from app.core.schemas import ApiModel, Email


def _check_policy(value: str) -> str:
    if not any(c.isupper() for c in value):
        raise ValueError("Password needs at least one uppercase letter")
    if not any(not c.isalnum() and not c.isspace() for c in value):
        raise ValueError("Password needs at least one special character")
    return value


class SignupRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=8, max_length=128)

    _policy = field_validator("password")(_check_policy)


class ForgotPasswordRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email


class ResetPasswordRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    code: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=128)

    _policy = field_validator("new_password")(_check_policy)


class LoginRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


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
    is_admin: bool = False


class PendingUserRead(ApiModel):
    """A verified account waiting for the owner."""

    email: str
    created_at: datetime


class PendingUserList(ApiModel):
    items: list[PendingUserRead]
    total: int


class ApproveUserRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email


class CsrfTokenRead(ApiModel):
    """CSRF token to send as X-CSRF-Token on mutating requests."""

    csrf_token: str = Field(min_length=1)
