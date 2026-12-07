"""Params of the jobs a user can start on a remote machine (P11.3)."""

from typing import Annotated

from pydantic import ConfigDict, Field, StringConstraints, field_validator

from app.core.schemas import ApiModel


def _no_dot_segments(value: str) -> str:
    """Refuse `.` and `..` path segments, which the character patterns allow."""
    if any(part in {".", ".."} for part in value.split("/")):
        raise ValueError("'.' and '..' are not allowed")
    return value


def safe_relative_path(value: str) -> str:
    """A path inside a folder: `/`-separated names, never absolute or escaping."""
    if not value or value.startswith("/") or "\\" in value or ":" in value:
        raise ValueError("must be a relative path with '/' separators")
    if any(ord(char) < 32 or char == "\x7f" for char in value):
        raise ValueError("control characters are not allowed")
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("empty, '.' and '..' segments are not allowed")
    # Windows drops a trailing dot or space: `foo.` would land on `foo`.
    if any(part.endswith((".", " ")) for part in parts):
        raise ValueError("a segment may not end with '.' or a space")
    if parts[0].lower() == ".cache":
        raise ValueError("'.cache' is the Hub library's own folder")
    return value


def _no_trailing_dot(value: str) -> str:
    if value.endswith("."):
        raise ValueError("may not end with '.'")
    return value


class ModelDownloadParams(ApiModel):
    """Params of a remote `model_download` job (`contracts/P11.3.openapi.json`)."""

    model_config = ConfigDict(extra="forbid")

    repo_id: Annotated[
        str,
        StringConstraints(max_length=200, pattern=r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$"),
    ]
    revision: Annotated[
        str,
        StringConstraints(min_length=1, max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$"),
    ] = "main"
    filename: Annotated[str, StringConstraints(max_length=255)] | None = None
    target_dir_name: Annotated[
        str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
    ]
    max_bytes: Annotated[int, Field(ge=1, strict=True)] | None = None

    _repo = field_validator("repo_id")(_no_dot_segments)
    _folder = field_validator("target_dir_name")(_no_trailing_dot)

    @field_validator("filename")
    @classmethod
    def _safe_filename(cls, value: str | None) -> str | None:
        return None if value is None else safe_relative_path(value)
