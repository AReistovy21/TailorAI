"""The providers this server knows, looked up by id."""

from app.lab.machines.providers.errors import ProviderNotFoundError
from app.lab.machines.providers.protocol import MachineProvider


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, MachineProvider] = {}

    def register(self, provider: MachineProvider) -> None:
        provider_id = provider.metadata().id
        if provider_id in self._providers:
            raise ValueError(f"provider {provider_id} already registered")
        self._providers[provider_id] = provider

    def get(self, provider_id: str) -> MachineProvider:
        provider = self._providers.get(provider_id)
        if provider is None:
            raise ProviderNotFoundError(provider_id)
        return provider

    def all(self) -> list[MachineProvider]:
        return [self._providers[key] for key in sorted(self._providers)]
