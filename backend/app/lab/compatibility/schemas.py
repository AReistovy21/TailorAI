"""API shape of the compatibility verdict."""

from uuid import UUID

from pydantic import Field

from app.core.schemas import ApiModel


class CompatibilityQuery(ApiModel):
    engine: str = Field(max_length=100)
    weight_file: str = Field(max_length=300)
    gpu_arch: str | None = Field(default=None, pattern=r"^[0-9]+\.[0-9]+$")
    machine_id: UUID | None = None


class CompatibilityRead(ApiModel):
    enabled: bool
    blocked_reason: str | None
    weight_format: str | None
