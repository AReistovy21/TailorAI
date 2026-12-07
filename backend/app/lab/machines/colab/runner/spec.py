"""Validated specification and output metadata for Colab quantization (P11.8k)."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

type QuantType = Literal["Q4_K_M", "Q5_K_M", "Q6_K", "Q8_0"]
type Accelerator = Literal["T4", "L4", "A100", "G4"]

ALLOWED_QUANT_TYPES: frozenset[str] = frozenset({"Q4_K_M", "Q5_K_M", "Q6_K", "Q8_0"})
ALLOWED_ACCELERATORS: frozenset[str] = frozenset({"T4", "L4", "A100", "G4"})
DEFAULT_MAX_BYTES: int = 40 * 1024 * 1024 * 1024  # 40 GiB
MAX_REPO_ID_LENGTH: int = 200

_SEGMENT_RE: re.Pattern[str] = re.compile(
    r"\A[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?\Z"
)
_SLUG_UNSAFE_RE: re.Pattern[str] = re.compile(r"[^A-Za-z0-9._-]+")
_DEVICE_NAMES: frozenset[str] = frozenset(
    {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    | {f"{port}{n}" for port in ("COM", "LPT") for n in "123456789"}
)


def _is_reserved_device_name(segment: str) -> bool:
    return segment.partition(".")[0].upper() in _DEVICE_NAMES


class QuantizeSpec(BaseModel):
    """Input parameters for one public Hugging Face -> GGUF job on Colab.

    Public models only: no Hugging Face token is accepted or ever sent to Colab.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    hf_repo: str = Field(min_length=3, max_length=MAX_REPO_ID_LENGTH)
    quant_type: QuantType
    accelerator: Accelerator | None = None
    high_ram: bool = False
    max_bytes: int = Field(default=DEFAULT_MAX_BYTES, gt=0)

    @field_validator("hf_repo")
    @classmethod
    def _validate_hf_repo(cls, value: str) -> str:
        if value != value.strip() or any(ord(ch) < 0x20 for ch in value):
            raise ValueError("hf_repo must not contain whitespace or control chars")
        parts = value.split("/")
        if len(parts) != 2:
            raise ValueError("hf_repo must be '<owner>/<repo>'")
        for segment in parts:
            if (
                not segment
                or ".." in segment
                or _SEGMENT_RE.fullmatch(segment) is None
                or _is_reserved_device_name(segment)
            ):
                raise ValueError("hf_repo contains an invalid segment")
        return value

    @field_validator("max_bytes", mode="before")
    @classmethod
    def _reject_bool_max_bytes(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("max_bytes must be a positive integer")
        return value


def output_filename_for_spec(spec: QuantizeSpec) -> str:
    """Compute the deterministic local GGUF filename `{slug}-{quant_type}.gguf`."""
    raw_slug = _SLUG_UNSAFE_RE.sub("-", spec.hf_repo.replace("/", "-")).strip("-.")
    if not raw_slug or ".." in raw_slug or _is_reserved_device_name(raw_slug):
        raw_slug = "model"
    return f"{raw_slug}-{spec.quant_type}.gguf"


@dataclass(frozen=True)
class RunResult:
    """Verified local GGUF artifact returned by `ColabQuantizeRunner.run`."""

    path: Path
    size: int
    sha256: str
