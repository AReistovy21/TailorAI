"""API shapes of the tutor's model settings."""

from typing import Annotated, Literal

from pydantic import StringConstraints

from app.core.schemas import ApiModel

AiProvider = Literal["anthropic", "gemini", "claude_code"]
PROVIDERS: tuple[AiProvider, ...] = ("anthropic", "gemini", "claude_code")
KEYLESS: AiProvider = "claude_code"  # the user's own CLI login; no key is stored


class AiKeyWrite(ApiModel):
    api_key: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=8, max_length=512)
    ]


class AiPreferenceWrite(ApiModel):
    provider: AiProvider
    model: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[\w.:/-]+$"
        ),
    ]


class AiSettingsRead(ApiModel):
    """Which providers have a key, and the model the tutor uses. Never a key."""

    configured: list[AiProvider]
    provider: AiProvider | None
    model: str | None
    ocr_provider: AiProvider | None = None
    ocr_model: str | None = None
