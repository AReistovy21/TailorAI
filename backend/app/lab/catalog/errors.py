"""Domain errors of the catalog; messages never carry the token."""

from app.core.errors import DomainError


class HubAccessDeniedError(DomainError):
    status = 502

    def __init__(self) -> None:
        super().__init__("hub_access_denied", "The Hugging Face Hub refused access")


class InvalidModelConfigError(DomainError):
    status = 422

    def __init__(self) -> None:
        super().__init__(
            "invalid_model_config", "The model config.json is missing or unusable"
        )


class HubUnavailableError(DomainError):
    status = 502

    def __init__(self) -> None:
        super().__init__("hub_unavailable", "The Hugging Face Hub is unavailable")
