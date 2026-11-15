"""API shapes of Suite login."""

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel, Email


class LoginRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=1, max_length=128)
