"""The providers this server ships with, registered in one place."""

from app.lab.machines.providers.modal_provider import build_modal_provider
from app.lab.machines.providers.registry import ProviderRegistry
from app.lab.machines.providers.runpod import build_runpod_provider
from app.lab.machines.providers.vastai import build_vastai_provider


def build_registry() -> ProviderRegistry:
    registry = ProviderRegistry()
    registry.register(build_runpod_provider())
    registry.register(build_vastai_provider())
    modal = build_modal_provider()  # None when the optional `modal` extra is missing
    if modal is not None:
        registry.register(modal)
    return registry
