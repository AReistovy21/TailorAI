"""Errors of the cloud providers; messages never carry credentials."""

from app.core.errors import (
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
    UnprocessableError,
)


class InvalidProviderCredentialsError(UnprocessableError):
    def __init__(self) -> None:
        super().__init__(
            "invalid_provider_credentials", "The provider did not accept these keys"
        )


class ProviderUnavailableError(ServiceUnavailableError):
    def __init__(self) -> None:
        super().__init__(
            "provider_unavailable", "The provider cannot be reached right now"
        )


class ProviderNotFoundError(NotFoundError):
    def __init__(self, provider_id: str) -> None:
        super().__init__("provider_not_found", f"Unknown provider {provider_id}.")


class InstanceNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("instance_not_found", "The provider has no such instance")


class OperationNotSupportedError(ConflictError):
    def __init__(self) -> None:
        super().__init__(
            "operation_not_supported", "This provider cannot do that on an instance"
        )


class CredentialsMissingError(NotFoundError):
    def __init__(self) -> None:
        super().__init__(
            "provider_not_connected", "Connect this provider with your keys first"
        )
