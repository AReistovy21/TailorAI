"""Agent settings, from the environment and the command line only."""

from dataclasses import dataclass, field
from urllib.parse import urlsplit

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


class ConfigError(Exception):
    """The settings are missing or unsafe."""


@dataclass(frozen=True)
class Config:
    url: str
    token: str = field(repr=False)


def load_config(url: str | None, token: str | None, insecure_dev: bool) -> Config:
    """Check the server URL (https only, plain http to localhost with the dev flag)."""
    if not token:
        raise ConfigError("Set TAILORAI_TOKEN to the token shown when you added it.")
    parts = urlsplit(url or "")
    is_local_http = parts.scheme == "http" and parts.hostname in LOCAL_HOSTS
    if parts.scheme != "https" and not (insecure_dev and is_local_http):
        raise ConfigError(
            "TAILORAI_URL must start with https:// "
            "(http://localhost only with --insecure-dev)."
        )
    if not parts.hostname or parts.username or parts.password:
        raise ConfigError("TAILORAI_URL must be a plain server address.")
    return Config((url or "").rstrip("/"), token)
