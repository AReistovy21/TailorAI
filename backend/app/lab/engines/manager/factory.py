"""Picks the install strategy of a provider."""

from pathlib import Path

from app.lab.engines.manager.domain import Provider
from app.lab.engines.manager.downloader import Downloader
from app.lab.engines.manager.host import Host
from app.lab.engines.manager.strategies import (
    BaseEngineStrategy,
    DockerStrategy,
    GitHubReleaseStrategy,
    LocalBinaryStrategy,
    UvVenvStrategy,
)


class ProviderFactory:
    def __init__(
        self, engines_dir: Path, host: Host, downloader: Downloader, local_dir: Path
    ) -> None:
        self._strategies: dict[Provider, BaseEngineStrategy] = {
            Provider.GITHUB: GitHubReleaseStrategy(engines_dir, host, downloader),
            Provider.UV: UvVenvStrategy(engines_dir, host),
            Provider.DOCKER: DockerStrategy(engines_dir, host),
            Provider.LOCAL: LocalBinaryStrategy(engines_dir, host, local_dir),
        }

    def for_provider(self, provider: Provider) -> BaseEngineStrategy:
        return self._strategies[provider]
