"""FitPipelineConfig: the central parameters of the Fit pipeline."""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field

NonNegativeGb = Annotated[float, Field(ge=0)]


class FitPipelineConfig(BaseModel):
    """Pipeline parameters read from fit_config.json, overridden by the environment.

    Field aliases are the variable names, used both as JSON keys and env vars.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    mu_perc: float = Field(alias="FIT_MU_PERC", ge=0, lt=1)
    headroom_min_gb: NonNegativeGb = Field(alias="FIT_HEADROOM_MIN_GB")
    concurrency_factor: float = Field(alias="FIT_CONCURRENCY_FACTOR", gt=0)
    # GB of VRAM each inference engine reserves on every GPU it runs on.
    engine_overhead_map: dict[str, NonNegativeGb] = Field(
        alias="FIT_ENGINE_OVERHEAD_MAP", min_length=1
    )

    @classmethod
    def load(cls, path: Path, environ: Mapping[str, str]) -> Self:
        """Read `path`, then apply each FIT_* variable set in `environ` (as JSON)."""
        data: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
        for field in cls.model_fields.values():
            name = field.alias
            if name is not None and name in environ:
                data[name] = json.loads(environ[name])
        return cls.model_validate(data)
