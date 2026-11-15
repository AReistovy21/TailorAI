"""Application settings read from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Connection settings for the Suite section."""

    suite_database_url: str
    redis_url: str

    @classmethod
    def from_env(cls) -> "Settings":
        """Read the settings from the environment; fail fast when one is missing."""
        return cls(
            suite_database_url=_required("SUITE_DATABASE_URL"),
            redis_url=_required("REDIS_URL"),
        )


def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Environment variable {name} is not set")
    return value
