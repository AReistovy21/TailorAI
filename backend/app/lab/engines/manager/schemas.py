"""API shapes of the engine manager."""

from typing import Annotated, Literal, Self

from pydantic import ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel

from app.core.schemas import ApiModel
from app.lab.engines.manager.domain import (
    CatalogEntry,
    EngineSession,
    InstalledEngine,
)


class CatalogEntryRead(ApiModel):
    id: str
    name: str
    provider: str
    version: str
    supported_formats: list[str]
    installed: bool

    @classmethod
    def from_domain(cls, entry: CatalogEntry, *, installed: bool) -> Self:
        return cls(
            id=entry.id,
            name=entry.name,
            provider=entry.provider.value,
            version=entry.version,
            supported_formats=list(entry.supported_formats),
            installed=installed,
        )


class InstalledEngineRead(ApiModel):
    id: str
    name: str
    provider: str
    version: str
    supported_formats: list[str]
    api_style: str

    @classmethod
    def from_domain(cls, engine: InstalledEngine) -> Self:
        return cls(
            id=engine.id,
            name=engine.name,
            provider=engine.provider.value,
            version=engine.version,
            supported_formats=list(engine.supported_formats),
            api_style=engine.api_style,
        )


class EngineSessionRead(ApiModel):
    id: str
    engine_id: str
    base_url: str

    @classmethod
    def from_domain(cls, session: EngineSession) -> Self:
        return cls(
            id=str(session.id), engine_id=session.engine_id, base_url=session.base_url
        )


class CatalogList(ApiModel):
    items: list[CatalogEntryRead]
    total: int


class InstalledList(ApiModel):
    items: list[InstalledEngineRead]
    total: int


class SessionList(ApiModel):
    items: list[EngineSessionRead]
    total: int


class _Body(ApiModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True
    )


class EngineInstallCreate(_Body):
    engine_id: str = Field(min_length=1, max_length=64)


class LocalEngineCreate(_Body):
    binary_path: str = Field(min_length=1, max_length=1000)
    name: str = Field(min_length=1, max_length=100)
    supported_formats: list[str] = Field(min_length=1, max_length=10)
    preset_type: Literal["llama_cpp", "openai", "custom"]
    custom_args: list[Annotated[str, StringConstraints(max_length=200)]] | None = Field(
        default=None, max_length=50
    )


class LocalEngineUpload(_Body):
    """The text fields of the multipart form that carries the engine files."""

    name: str = Field(min_length=1, max_length=100)
    supported_formats: list[str] = Field(min_length=1, max_length=10)
    preset_type: Literal["llama_cpp", "openai", "custom"]
    executable: str = Field(min_length=1, max_length=255)
    custom_args: list[Annotated[str, StringConstraints(max_length=200)]] | None = Field(
        default=None, max_length=50
    )


class SessionCreate(EngineInstallCreate):
    model_file: str = Field(min_length=1, max_length=400)
    gpu_layers: int = Field(default=0, ge=0, le=999)
    context_size: int = Field(default=4096, ge=256, le=131072)
