"""Errors of the Hugging Face connector; messages never carry the token."""


class HubError(Exception):
    """The Hub could not be reached or answered with an unusable response."""


class ModelNotFoundError(HubError):
    """The Hub has no such model (HTTP 404)."""


class HubAccessError(HubError):
    """The Hub refused access (401/403), typically a gated model without access."""

    def __init__(self, status: int) -> None:
        super().__init__(f"Hub refused access (HTTP {status})")
        self.status = status
