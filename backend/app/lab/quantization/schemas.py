"""API shape of the quantization routes."""

import re
from datetime import datetime
from uuid import UUID

from pydantic import ConfigDict, Field, model_validator

from app.core.errors import UnprocessableError
from app.core.schemas import ApiModel
from app.lab.machines.colab.runner.spec import Accelerator
from app.lab.quantization.contract import Calibration, Output
from app.lab.quantization.gguf.plugin import BITS_TO_GGUF_TYPE

MAX_OVERRIDE_PATTERN_LENGTH: int = 200
MAX_OVERRIDE_ENTRIES: int = 512


class QuantizationCreate(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")

    source_model: str = Field(min_length=1, max_length=300)
    method: str = Field(min_length=1, max_length=50)
    format: str = Field(min_length=1, max_length=50)
    engine: str = Field(min_length=1, max_length=100)
    calibration_dataset: str | None = Field(default=None, max_length=300)
    gpu_arch: str | None = Field(default=None, pattern=r"^[0-9]+\.[0-9]+$")
    machine_id: UUID | None = None
    accelerator: Accelerator | None = None  # Colab only; None = Colab's default
    tensor_overrides: dict[str, int] | None = Field(
        default=None, max_length=MAX_OVERRIDE_ENTRIES
    )

    @model_validator(mode="after")
    def _validate_tensor_overrides(self) -> "QuantizationCreate":
        if not self.tensor_overrides:
            return self
        if self.method != "gguf":
            raise UnprocessableError(
                "overrides_not_supported",
                "Tensor overrides are only supported for the gguf method.",
            )
        for pattern, bits in self.tensor_overrides.items():
            if (
                not pattern
                or len(pattern) > MAX_OVERRIDE_PATTERN_LENGTH
                or "\x00" in pattern
            ):
                raise UnprocessableError(
                    "override_pattern_invalid",
                    "Override pattern must be 1..200 characters without NUL bytes.",
                )
            try:
                # Compiled only to validate syntax; never executed on user data.
                re.compile(pattern)
            except re.error:
                raise UnprocessableError(
                    "override_pattern_invalid",
                    "Override pattern is not a valid regular expression.",
                ) from None
            if bits not in BITS_TO_GGUF_TYPE:
                raise UnprocessableError(
                    "override_bits_unsupported",
                    f"Unsupported override bit width: {bits}.",
                )
        return self


class OptionsQuery(ApiModel):
    engine: str = Field(min_length=1, max_length=100)
    gpu_arch: str | None = Field(default=None, pattern=r"^[0-9]+\.[0-9]+$")
    machine_id: UUID | None = None


class QuantizationOption(ApiModel):
    method: str
    label: str
    output: Output
    format: str
    enabled: bool
    blocked_reason: str | None
    calibration: Calibration
    typical_seconds: int


class QuantizationOptionList(ApiModel):
    items: list[QuantizationOption]


class QuantizationRunRead(ApiModel):
    id: UUID
    job_id: UUID
    source_model: str
    method: str
    format: str
    engine: str
    calibration_dataset: str | None
    recipe_hash: str
    machine_id: UUID
    status: str
    error_code: str | None
    message: str | None
    created_at: datetime
    duration_seconds: int | None
    artifact_id: UUID | None


class QuantizationRunList(ApiModel):
    items: list[QuantizationRunRead]
    total: int
