"""Application settings read from environment variables."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = BACKEND_DIR / "data"


@dataclass(frozen=True)
class Settings:
    """Connection settings, the browser origin and the data directory."""

    core_database_url: str
    redis_url: str
    allowed_origin: str
    # Where uploaded notes and other files live.
    data_dir: Path = DEFAULT_DATA_DIR
    # Fernet key for the secrets saved per user (provider API keys, OAuth tokens);
    # without it they cannot be saved.
    credentials_key: str | None = field(default=None, repr=False)
    # Public deployment: only these emails (lowercase) may sign up; None = open.
    signup_allowed_emails: frozenset[str] | None = None
    # Public deployment: every new account waits for the owner to approve it.
    signup_requires_approval: bool = False
    # Owners: see and approve the accounts that wait, and get an email for each.
    admin_emails: frozenset[str] = frozenset()
    # Reverse proxies in front of the app whose X-Forwarded-* headers are trusted
    # (0 = none); needed so cookies are `Secure` behind TLS termination.
    trusted_proxy_hops: int = 0
    # Email for sign-up codes; without smtp_host the code goes to the log (development).
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = field(default=None, repr=False)
    mail_from: str | None = None
    # Sign-in with Google / GitHub; a provider is offered only when both are set.
    google_client_id: str | None = None
    google_client_secret: str | None = field(default=None, repr=False)
    github_client_id: str | None = None
    github_client_secret: str | None = field(default=None, repr=False)
    # Read-only Google Drive sync (N4); falls back to the sign-in client when unset.
    google_drive_client_id: str | None = None
    google_drive_client_secret: str | None = field(default=None, repr=False)
    google_drive_redirect_uri: str | None = None
    # Own client for Google Calendar; falls back to the Drive client when unset.
    google_calendar_client_id: str | None = None
    google_calendar_client_secret: str | None = field(default=None, repr=False)
    google_calendar_redirect_uri: str | None = None
    # Lets users pick their own installed Claude Code CLI as the AI provider. Off by
    # default: on a public server it would spend the server owner's subscription.
    claude_code_enabled: bool = False
    # Each user connects their own Claude Code / agy login (N34), not a shared one.
    cli_homes: bool = False

    def __post_init__(self) -> None:
        _check_origin(self.allowed_origin)

    @classmethod
    def from_env(cls) -> "Settings":
        """Read the settings from the environment; fail fast when one is missing."""
        return cls(
            core_database_url=_required("CORE_DATABASE_URL"),
            redis_url=_required("REDIS_URL"),
            allowed_origin=_required("ALLOWED_ORIGIN"),
            data_dir=data_dir_from_env(),
            signup_allowed_emails=_emails_from_env("SIGNUP_ALLOWED_EMAILS"),
            admin_emails=_emails_from_env("ADMIN_EMAILS") or frozenset(),
            signup_requires_approval=os.environ.get("SIGNUP_REQUIRES_APPROVAL", "")
            .strip()
            .lower()
            in ("1", "true", "yes"),
            trusted_proxy_hops=_proxy_hops_from_env(),
            # HF_TOKEN_KEY is the old name, still set on the deployed server.
            credentials_key=os.environ.get("CREDENTIALS_KEY")
            or os.environ.get("HF_TOKEN_KEY")
            or None,
            smtp_host=os.environ.get("SMTP_HOST") or None,
            smtp_port=int(os.environ.get("SMTP_PORT") or 587),
            smtp_user=os.environ.get("SMTP_USER") or None,
            smtp_password=os.environ.get("SMTP_PASSWORD") or None,
            mail_from=os.environ.get("MAIL_FROM") or None,
            google_client_id=os.environ.get("GOOGLE_CLIENT_ID") or None,
            google_client_secret=os.environ.get("GOOGLE_CLIENT_SECRET") or None,
            google_drive_client_id=os.environ.get("GOOGLE_DRIVE_CLIENT_ID")
            or os.environ.get("GOOGLE_CLIENT_ID")
            or None,
            google_drive_client_secret=os.environ.get("GOOGLE_DRIVE_CLIENT_SECRET")
            or os.environ.get("GOOGLE_CLIENT_SECRET")
            or None,
            google_drive_redirect_uri=os.environ.get("GOOGLE_DRIVE_REDIRECT_URI")
            or None,
            google_calendar_client_id=os.environ.get("GOOGLE_CALENDAR_CLIENT_ID")
            or None,
            google_calendar_client_secret=os.environ.get(
                "GOOGLE_CALENDAR_CLIENT_SECRET"
            )
            or None,
            google_calendar_redirect_uri=os.environ.get("GOOGLE_CALENDAR_REDIRECT_URI")
            or None,
            github_client_id=os.environ.get("GITHUB_CLIENT_ID") or None,
            github_client_secret=os.environ.get("GITHUB_CLIENT_SECRET") or None,
            claude_code_enabled=os.environ.get("CLAUDE_CODE_ENABLED", "").strip()
            == "1",
            cli_homes=os.environ.get("CLI_HOMES", "").strip() == "1",
        )


def _emails_from_env(name: str) -> frozenset[str] | None:
    raw = os.environ.get(name)
    if not raw:
        return None
    return frozenset(e.strip().lower() for e in raw.split(",") if e.strip())


def _proxy_hops_from_env() -> int:
    raw = os.environ.get("TRUSTED_PROXY_HOPS") or "0"
    if not raw.isdigit():
        raise RuntimeError("TRUSTED_PROXY_HOPS must be a non-negative integer")
    return int(raw)


def data_dir_from_env() -> Path:
    """Where the backend keeps uploaded files (LAB_DATA_DIR is the old name)."""
    return Path(
        os.environ.get("DATA_DIR") or os.environ.get("LAB_DATA_DIR") or DEFAULT_DATA_DIR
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
