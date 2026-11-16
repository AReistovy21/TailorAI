"""Application settings read from environment variables."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_FIT_CONFIG_PATH = BACKEND_DIR / "fit_config.json"
DEFAULT_FIT_GPU_CATALOG_PATH = (
    BACKEND_DIR / "app" / "fit" / "recommend" / "gpu_catalog.json"
)
# Written by the snapshot sync job; the engine only ever reads it.
DEFAULT_FIT_SNAPSHOT_PATH = BACKEND_DIR / "data" / "fit_snapshot.duckdb"

# The 9B variant can be set instead on workstations with 32+ GB RAM.
DEFAULT_FIT_LOCAL_MODEL_PATH = "models/gemma-2-2b-it-q4_k_m.gguf"


@dataclass(frozen=True)
class Settings:
    """Connection settings, the browser origin and the Fit engine's files."""

    suite_database_url: str
    redis_url: str
    allowed_origin: str
    fit_config_path: Path = DEFAULT_FIT_CONFIG_PATH
    fit_snapshot_path: Path = DEFAULT_FIT_SNAPSHOT_PATH
    fit_gpu_catalog_path: Path = DEFAULT_FIT_GPU_CATALOG_PATH
    fit_local_model_path: str = DEFAULT_FIT_LOCAL_MODEL_PATH
    # Company HF token (gated models); repr=False keeps it out of logs.
    hf_token: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        _check_origin(self.allowed_origin)

    @classmethod
    def from_env(cls) -> "Settings":
        """Read the settings from the environment; fail fast when one is missing."""
        return cls(
            suite_database_url=_required("SUITE_DATABASE_URL"),
            redis_url=_required("REDIS_URL"),
            allowed_origin=_required("ALLOWED_ORIGIN"),
            fit_config_path=Path(
                os.environ.get("FIT_CONFIG_PATH") or DEFAULT_FIT_CONFIG_PATH
            ),
            fit_snapshot_path=Path(
                os.environ.get("FIT_SNAPSHOT_PATH") or DEFAULT_FIT_SNAPSHOT_PATH
            ),
            fit_gpu_catalog_path=Path(
                os.environ.get("FIT_GPU_CATALOG_PATH") or DEFAULT_FIT_GPU_CATALOG_PATH
            ),
            fit_local_model_path=os.environ.get("FIT_LOCAL_MODEL_PATH")
            or DEFAULT_FIT_LOCAL_MODEL_PATH,
            hf_token=os.environ.get("HF_TOKEN") or None,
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
