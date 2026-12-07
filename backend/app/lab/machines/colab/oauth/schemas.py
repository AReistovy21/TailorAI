"""Pydantic response schemas for Google Colab OAuth routes (P11.8k)."""

from app.core.schemas import ApiModel


class ColabOAuthStartResponse(ApiModel):
    """Response body of `POST .../colab/oauth/start`."""

    authorization_url: str


class ColabOAuthStatusResponse(ApiModel):
    """Response body of `GET .../colab/oauth/status`."""

    connected: bool
