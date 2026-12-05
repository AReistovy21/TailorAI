"""API shapes of a verification and of a verified generation."""

import uuid
from typing import Annotated

from pydantic import AfterValidator, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.core.schemas import ApiModel
from app.lab.generation.schemas import GenerationCreate
from app.lab.verification.gates import GateName, Language


def _unique(gates: list[GateName]) -> list[GateName]:
    if len(set(gates)) != len(gates):
        raise ValueError("gates must be unique")
    return gates


Gates = Annotated[
    list[GateName], Field(min_length=1, max_length=3), AfterValidator(_unique)
]
# Execute gets this plus START_UP_ALLOWANCE_S; up to 15 minutes for tests and builds.
TimeoutSeconds = Annotated[int, Field(ge=1, le=900)]


class VerificationCreate(ApiModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True
    )

    language: Language
    code: str = Field(min_length=1, max_length=20000)
    gates: Gates
    timeout_seconds: TimeoutSeconds = 60
    machine_id: uuid.UUID | None = None


class VerifiedGenerationCreate(GenerationCreate):
    """The fields of a generation (P01.15, P7.1), plus the gates and the retries."""

    max_tokens: int = Field(default=512, ge=1, le=2048)
    language: Language
    gates: Gates
    timeout_seconds: TimeoutSeconds = 60
    max_attempts: int = Field(default=3, ge=1, le=5)
    temperature_start: float = Field(default=0.2, ge=0, le=1)
    temperature_step: float = Field(default=0.2, ge=0.05, le=0.5)
