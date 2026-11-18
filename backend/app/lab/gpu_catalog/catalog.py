"""Static, versioned catalog of GPU physical specs, read from a controlled file.

Bandwidth and TFLOPs live only here: marketplaces and the snapshot never feed them.
"""

import json
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

# "printed": dense value as printed by the vendor.
# "half_of_sparse": the vendor prints only the with-sparsity value, dense is half.
TflopsBasis = Literal["printed", "half_of_sparse"]


class GpuSpec(BaseModel):
    """Physical specs of one GPU model, from the vendor's own page."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    gpu_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    vram_gb: float = Field(gt=0)
    memory_bandwidth_gbs: float = Field(gt=0)
    fp16_tensor_tflops: float = Field(gt=0)
    fp16_tflops_basis: TflopsBasis
    source_url: str = Field(pattern=r"^https://")


class GpuCatalog(BaseModel):
    """The whole catalog; immutable once loaded."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str = Field(pattern=r"^\d{4}\.\d{2}\.\d+$")
    gpus: tuple[GpuSpec, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_ids(self) -> Self:
        ids = [gpu.gpu_id for gpu in self.gpus]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate gpu_id in the GPU catalog")
        return self

    def get(self, gpu_id: str) -> GpuSpec | None:
        """Return the spec of `gpu_id`, or None when the catalog does not list it."""
        return next((gpu for gpu in self.gpus if gpu.gpu_id == gpu_id), None)

    @classmethod
    def load(cls, path: Path) -> Self:
        """Read and validate `path`; raises at startup when the file is malformed."""
        return cls.model_validate(json.loads(path.read_text(encoding="utf-8")))
