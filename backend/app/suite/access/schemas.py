"""API shapes of the Suite access endpoints."""

from pydantic import Field

from app.core.schemas import ApiModel


class CsrfTokenRead(ApiModel):
    """CSRF token to send as X-CSRF-Token on mutating requests."""

    csrf_token: str = Field(min_length=1)
