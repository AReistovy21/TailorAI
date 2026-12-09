"""API shapes of the tutor's model settings."""

from typing import Annotated, Literal

from pydantic import StringConstraints

from app.core.schemas import ApiModel

AiProvider = Literal["anthropic", "gemini", "claude_code", "agy_gemini", "bedrock"]
PROVIDERS: tuple[AiProvider, ...] = (
    "anthropic",
    "gemini",
    "claude_code",
    "agy_gemini",
    "bedrock",
)
# The user's own CLI login (claude, agy) or the server's AWS role: no key is stored.
KEYLESS_PROVIDERS: frozenset[AiProvider] = frozenset(
    {"claude_code", "agy_gemini", "bedrock"}
)
# Starts with a letter or digit, so a model id can never be read as a CLI flag.
MODEL_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.:/-]*$"


class AiKeyWrite(ApiModel):
    api_key: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=8, max_length=512)
    ]


class AiPreferenceWrite(ApiModel):
    provider: AiProvider
    model: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=100,
            pattern=MODEL_ID_PATTERN,
        ),
    ]


class AiSettingsRead(ApiModel):
    """Which providers have a key, and the model the tutor uses. Never a key."""

    configured: list[AiProvider]
    provider: AiProvider | None
    model: str | None
    ocr_provider: AiProvider | None = None
    ocr_model: str | None = None
