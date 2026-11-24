"""Immutable quantization recipe with a canonical hash."""

import hashlib
import json
from typing import Annotated

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel

Bits = Annotated[int, Field(ge=1, le=32)]


class Recipe(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(frozen=True, extra="forbid")

    source_model: str = Field(min_length=1, max_length=300)
    method: str = Field(min_length=1, max_length=50)
    format: str = Field(min_length=1, max_length=50)
    calibration_dataset: str | None = Field(default=None, max_length=300)
    tensor_overrides: dict[str, Bits] = Field(default_factory=dict)  # used by P5.3
    pre_transforms: tuple[str, ...] = ()  # applied in order; used by P5.3b

    def hash(self) -> str:
        """SHA-256 of the sorted-key compact JSON of the recipe."""
        canonical = json.dumps(
            self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(canonical.encode()).hexdigest()
