"""API shape of the calibration set routes."""

from datetime import datetime
from pathlib import Path
from typing import NamedTuple
from uuid import UUID

from pydantic import ConfigDict, Field, field_validator

from app.core.schemas import ApiModel

DATA = Path(__file__).parent.parent / "calibration_data"


class Profile(NamedTuple):
    domain_file: Path
    general_file: Path


# Adding a profile = a data file in calibration_data/ plus one entry here.
PROFILES = {
    name: Profile(DATA / f"{name}.txt", DATA / "general.txt")
    for name in ("programmer", "finance", "hr")
}


class CalibrationSetCreate(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(extra="forbid")

    profile: str
    domain_share: float = Field(default=0.7, ge=0, le=1)

    @field_validator("profile")
    @classmethod
    def _known(cls, value: str) -> str:
        if value not in PROFILES:
            raise ValueError(f"profile must be one of {sorted(PROFILES)}")
        return value


class CalibrationSetRead(ApiModel):
    model_config = ApiModel.model_config | ConfigDict(from_attributes=True)

    id: UUID
    profile: str
    name: str
    sha256: str
    domain_share: float
    created_at: datetime


class CalibrationSetList(ApiModel):
    items: list[CalibrationSetRead]
    total: int
