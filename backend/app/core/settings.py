"""Application settings read from environment variables."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_LAB_DATA_DIR = BACKEND_DIR / "data"
DEFAULT_GPU_CATALOG_PATH = (
    BACKEND_DIR / "app" / "lab" / "gpu_catalog" / "gpu_catalog.json"
)

# The 9B variant can be set instead on workstations with 32+ GB RAM.
DEFAULT_LOCAL_MODEL_PATH = "models/gemma-2-2b-it-q4_k_m.gguf"
# Local-only container image for the D3 sandbox; never pulled at run time.
DEFAULT_SANDBOX_IMAGE = "tailorai-sandbox:latest"


@dataclass(frozen=True)
class Settings:
    """Connection settings, the browser origin and the local engine's files."""

    core_database_url: str
    redis_url: str
    allowed_origin: str
    # Lab database (decision D1); unset until a feature needs it.
    lab_database_url: str | None = None
    gpu_catalog_path: Path = DEFAULT_GPU_CATALOG_PATH
    lab_data_dir: Path = DEFAULT_LAB_DATA_DIR
    local_model_path: str = DEFAULT_LOCAL_MODEL_PATH
    sandbox_image: str = DEFAULT_SANDBOX_IMAGE
    # Remove orphan sandbox containers at start; off for tests, which share the
    # host's runtime with a running dev server.
    sandbox_cleanup_on_start: bool = False
    # Launcher of the pinned pi harness (P8.7) as an argv string, e.g.
    # `node <pi>/dist/bundle/cli.js` (a .cmd launcher is refused on Windows);
    # split with shlex, never run by a shell.
    pi_command: str | None = None
    # Company HF token (gated models); repr=False keeps it out of logs.
    hf_token: str | None = field(default=None, repr=False)
    # Fernet key for users' HF tokens and cloud provider keys; without it they
    # cannot be saved.
    hf_token_key: str | None = field(default=None, repr=False)
    # llama.cpp tools folder and the Python that runs its converter (GGUF).
    llama_cpp_dir: Path | None = None
    llama_convert_python: str | None = None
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
    # Google Colab OAuth (P11.8k); both must be set to enable Colab OAuth routes.
    colab_oauth_client_id: str | None = field(default=None, repr=False)
    colab_oauth_client_secret: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        _check_origin(self.allowed_origin)

    @classmethod
    def from_env(cls) -> "Settings":
        """Read the settings from the environment; fail fast when one is missing."""
        return cls(
            core_database_url=_required("CORE_DATABASE_URL"),
            redis_url=_required("REDIS_URL"),
            allowed_origin=_required("ALLOWED_ORIGIN"),
            lab_database_url=os.environ.get("LAB_DATABASE_URL") or None,
            gpu_catalog_path=Path(
                os.environ.get("GPU_CATALOG_PATH") or DEFAULT_GPU_CATALOG_PATH
            ),
            lab_data_dir=lab_data_dir_from_env(),
            local_model_path=os.environ.get("LOCAL_MODEL_PATH")
            or DEFAULT_LOCAL_MODEL_PATH,
            sandbox_image=os.environ.get("SANDBOX_IMAGE") or DEFAULT_SANDBOX_IMAGE,
            sandbox_cleanup_on_start=True,
            pi_command=os.environ.get("PI_COMMAND") or None,
            llama_cpp_dir=Path(d) if (d := os.environ.get("LLAMA_CPP_DIR")) else None,
            llama_convert_python=os.environ.get("LLAMA_CONVERT_PYTHON") or None,
            signup_allowed_emails=_emails_from_env("SIGNUP_ALLOWED_EMAILS"),
            admin_emails=_emails_from_env("ADMIN_EMAILS") or frozenset(),
            signup_requires_approval=os.environ.get("SIGNUP_REQUIRES_APPROVAL", "")
            .strip()
            .lower()
            in ("1", "true", "yes"),
            trusted_proxy_hops=_proxy_hops_from_env(),
            hf_token=os.environ.get("HF_TOKEN") or None,
            hf_token_key=os.environ.get("HF_TOKEN_KEY") or None,
            smtp_host=os.environ.get("SMTP_HOST") or None,
            smtp_port=int(os.environ.get("SMTP_PORT") or 587),
            smtp_user=os.environ.get("SMTP_USER") or None,
            smtp_password=os.environ.get("SMTP_PASSWORD") or None,
            mail_from=os.environ.get("MAIL_FROM") or None,
            google_client_id=os.environ.get("GOOGLE_CLIENT_ID") or None,
            google_client_secret=os.environ.get("GOOGLE_CLIENT_SECRET") or None,
            github_client_id=os.environ.get("GITHUB_CLIENT_ID") or None,
            github_client_secret=os.environ.get("GITHUB_CLIENT_SECRET") or None,
            colab_oauth_client_id=os.environ.get("COLAB_OAUTH_CLIENT_ID") or None,
            colab_oauth_client_secret=os.environ.get("COLAB_OAUTH_CLIENT_SECRET")
            or None,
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


def lab_data_dir_from_env() -> Path:
    """Where the profiler daemon and the backend share their files."""
    return Path(os.environ.get("LAB_DATA_DIR") or DEFAULT_LAB_DATA_DIR)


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
