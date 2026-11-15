"""Application settings read from environment variables."""

import os
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Settings:
    """Connection settings for the Suite section and the browser origin it serves."""

    suite_database_url: str
    redis_url: str
    allowed_origin: str
    max_users: int | None = None
    invite_ttl_hours: int = 72
    mail_enabled: bool = False
    air_gapped: bool = False
    require_admin_2fa: bool = True

    def __post_init__(self) -> None:
        _check_origin(self.allowed_origin)
        if self.max_users is not None and self.max_users < 1:
            raise ValueError("MAX_USERS must be at least 1")
        if not 1 <= self.invite_ttl_hours <= 168:
            raise ValueError("INVITE_TTL_HOURS must be between 1 and 168")

    @classmethod
    def from_env(cls) -> "Settings":
        """Read the settings from the environment; fail fast when one is missing."""
        raw_max = os.environ.get("MAX_USERS")
        raw_ttl = os.environ.get("INVITE_TTL_HOURS")
        raw_mail = os.environ.get("MAIL_ENABLED", "false").strip().lower()
        raw_air_gapped = os.environ.get("AIR_GAPPED", "false").strip().lower()
        raw_admin_2fa = os.environ.get("REQUIRE_ADMIN_2FA", "true").strip().lower()
        return cls(
            suite_database_url=_required("SUITE_DATABASE_URL"),
            redis_url=_required("REDIS_URL"),
            allowed_origin=_required("ALLOWED_ORIGIN"),
            max_users=int(raw_max) if raw_max else None,
            invite_ttl_hours=int(raw_ttl) if raw_ttl else 72,
            mail_enabled=raw_mail in {"1", "true", "yes"},
            air_gapped=raw_air_gapped in {"1", "true", "yes"},
            require_admin_2fa=raw_admin_2fa in {"1", "true", "yes"},
        )


def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Environment variable {name} is not set")
    return value


def _check_origin(origin: str) -> None:
    """Accept exactly one scheme://host[:port] origin; credentialed CORS forbids '*'."""
    parts = urlsplit(origin)
    is_origin = (
        parts.scheme in {"http", "https"}
        and bool(parts.netloc)
        and not {"*", ","} & set(origin)
        and origin == f"{parts.scheme}://{parts.netloc}"
    )
    if not is_origin:
        raise ValueError(
            f"ALLOWED_ORIGIN must be one explicit origin like https://host:port, "
            f"got {origin!r}"
        )
