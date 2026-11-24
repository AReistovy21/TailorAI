"""The registry finds providers by id and refuses duplicates and unknown ids."""

import dataclasses

import pytest

from app.lab.machines.providers.errors import ProviderNotFoundError
from app.lab.machines.providers.protocol import MachineProvider, RemoteInstance
from app.lab.machines.providers.registry import ProviderRegistry
from app.lab.machines.providers.tests.fake_provider import FakeProvider


def test_get_given_a_registered_id_returns_that_provider() -> None:
    registry = ProviderRegistry()
    runpod = FakeProvider("runpod")
    registry.register(runpod)

    assert registry.get("runpod") is runpod


def test_get_given_an_unknown_id_raises_provider_not_found() -> None:
    with pytest.raises(ProviderNotFoundError) as raised:
        ProviderRegistry().get("aws")

    assert raised.value.code == "provider_not_found"


def test_register_given_the_same_id_twice_raises() -> None:
    registry = ProviderRegistry()
    registry.register(FakeProvider("vastai"))

    with pytest.raises(ValueError):
        registry.register(FakeProvider("vastai"))


def test_all_returns_providers_sorted_by_id() -> None:
    registry = ProviderRegistry()
    registry.register(FakeProvider("vastai"))
    registry.register(FakeProvider("modal"))
    registry.register(FakeProvider("runpod"))

    assert [p.metadata().id for p in registry.all()] == ["modal", "runpod", "vastai"]


def test_dtos_are_immutable() -> None:
    instance = FakeProvider().list_instances({})[0]

    with pytest.raises(dataclasses.FrozenInstanceError):
        instance.name = "other"  # type: ignore[misc]  # frozen on purpose


def test_the_fake_follows_the_protocol() -> None:
    provider: MachineProvider = FakeProvider()
    instance: RemoteInstance = provider.start_instance({"api_key": "x"}, "i-1")

    assert instance.status == "running"
