"""API shape of quantized artifacts: never a file path."""

from datetime import datetime
from uuid import UUID

from app.core.schemas import ApiModel


class ArtifactRead(ApiModel):
    id: UUID
    source_model: str
    method: str
    format: str
    recipe_hash: str
    size_bytes: int
    sha256: str
    is_folder: bool
    created_at: datetime


class ArtifactList(ApiModel):
    items: list[ArtifactRead]
    total: int
