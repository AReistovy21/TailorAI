"""Domain errors of the engine registry."""

from app.core.errors import DomainError


class EngineNotInstalledError(DomainError):
    status = 409

    def __init__(self, name: str) -> None:
        super().__init__("engine_not_installed", f"Engine {name} has no adapter yet.")
