"""API shapes of the Hugging Face token; the token is never returned."""

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel


class HfTokenWrite(ApiModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    token: str = Field(min_length=1, max_length=256, pattern=r"^[!-~]+$")


class HfTokenStatus(ApiModel):
    is_set: bool
