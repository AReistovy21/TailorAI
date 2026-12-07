"""Validated specification and output metadata for Colab LoRA / QLoRA training."""

import re
from dataclasses import dataclass
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

type TrainMethod = Literal["lora", "qlora"]
type Accelerator = Literal["T4", "L4", "A100", "G4"]

ALLOWED_TRAIN_METHODS: frozenset[str] = frozenset({"lora", "qlora"})
ALLOWED_ACCELERATORS: frozenset[str] = frozenset({"T4", "L4", "A100", "G4"})
MAX_REPO_ID_LENGTH: int = 200
MAX_FILENAME_LENGTH: int = 200
REMOTE_WORK_DIR: str = "tailorai_train"
RESERVED_DATASET_FILENAMES: frozenset[str] = frozenset(
    {"worker.py", "worker.log", "pid", "result.json", "error.json"}
)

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


def _validate_safe_segment(segment: str) -> bool:
    return (
        bool(segment)
        and ".." not in segment
        and _SEGMENT_RE.fullmatch(segment) is not None
        and not _is_reserved_device_name(segment)
    )


class TrainSpec(BaseModel):
    """Input parameters for one public Hugging Face LoRA / QLoRA job on Colab.

    Public models only: no Hugging Face token is accepted or ever sent to Colab.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    hf_repo: str = Field(min_length=3, max_length=MAX_REPO_ID_LENGTH)
    method: TrainMethod
    rank: int = Field(default=16, ge=4, le=128)
    alpha: int = Field(default=32, ge=1, le=512)
    learning_rate: float = Field(default=0.0002, gt=0, le=1, allow_inf_nan=False)
    epochs: int = Field(default=1, ge=1, le=10)
    batch_size: int = Field(default=4, ge=1, le=64)
    max_seq_length: int = Field(default=1024, ge=128, le=8192)
    max_steps: int | None = Field(default=None, ge=1, le=100000)
    seed: int = Field(default=42, ge=0, le=2147483647)
    accelerator: Accelerator | None = None
    dataset_filename: str = Field(
        default="dataset.jsonl", min_length=1, max_length=MAX_FILENAME_LENGTH
    )

    @field_validator("hf_repo")
    @classmethod
    def _validate_hf_repo(cls, value: str) -> str:
        if value != value.strip() or any(ord(ch) < 0x20 for ch in value):
            raise ValueError("hf_repo must not contain whitespace or control chars")
        parts = value.split("/")
        if len(parts) != 2:
            raise ValueError("hf_repo must be '<owner>/<repo>'")
        for segment in parts:
            if not _validate_safe_segment(segment):
                raise ValueError("hf_repo contains an invalid segment")
        return value

    @field_validator("dataset_filename")
    @classmethod
    def _validate_dataset_filename(cls, value: str) -> str:
        if (
            value != value.strip()
            or any(ord(ch) < 0x20 for ch in value)
            or "/" in value
            or "\\" in value
            or not _validate_safe_segment(value)
            or value.lower() in RESERVED_DATASET_FILENAMES
        ):
            raise ValueError("dataset_filename must be a safe remote-relative filename")
        return value

    @model_validator(mode="after")
    def _reject_adapter_dirname_collision(self) -> Self:
        if self.dataset_filename == adapter_dirname_for_spec(self):
            raise ValueError(
                "dataset_filename must not collide with adapter output directory"
            )
        return self

    @field_validator(
        "rank",
        "alpha",
        "learning_rate",
        "epochs",
        "batch_size",
        "max_seq_length",
        "max_steps",
        "seed",
        mode="before",
    )
    @classmethod
    def _reject_bool_numbers(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("numeric training parameters must not be booleans")
        return value


def adapter_dirname_for_spec(spec: TrainSpec) -> str:
    """Compute the deterministic local adapter directory name for `spec`."""
    raw_slug = _SLUG_UNSAFE_RE.sub("-", spec.hf_repo.replace("/", "-")).strip("-.")
    if not raw_slug or ".." in raw_slug or _is_reserved_device_name(raw_slug):
        raw_slug = "model"
    return f"{raw_slug}-{spec.method}-adapter"


def remote_dataset_path(spec: TrainSpec) -> str:
    """Compute the remote-relative path where the uploaded JSONL dataset lives."""
    return f"{REMOTE_WORK_DIR}/{spec.dataset_filename}"


@dataclass(frozen=True)
class AdapterFileEntry:
    """Verified metadata for one saved adapter file returned by the worker."""

    path: str
    size: int
    sha256: str


@dataclass(frozen=True)
class TrainResult:
    """Parsed summary from the worker's atomic `result.json`."""

    files: tuple[AdapterFileEntry, ...]
    steps: int
    final_loss: float | None
