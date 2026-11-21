"""API shape of the catalog."""

from typing import Literal, Self

from pydantic import Field

from app.core.schemas import ApiModel, PageQuery
from app.lab.catalog.domain import (
    CatalogModel,
    CatalogPage,
    ModelRequirements,
    WeightFile,
)
from app.lab.catalog.families import Family

type FamilyId = Literal["llm", "bert", "embedding", "mdl"]


class FamilyRead(ApiModel):
    id: FamilyId
    label: str

    @classmethod
    def from_domain(cls, family: Family) -> Self:
        return cls.model_validate({"id": family.id, "label": family.label})


class FamilyList(ApiModel):
    items: list[FamilyRead]
    total: int


class CatalogQuery(PageQuery):
    family: FamilyId
    q: str | None = Field(default=None, max_length=100)
    gated: bool | None = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=100)


class CatalogModelRead(ApiModel):
    id: str
    family: FamilyId
    downloads: int
    likes: int
    gated: bool
    license: str | None
    last_modified: str | None

    @classmethod
    def from_domain(cls, model: CatalogModel) -> Self:
        return cls.model_validate(model.__dict__)


class CatalogModelList(ApiModel):
    items: list[CatalogModelRead]
    total: int

    @classmethod
    def from_domain(cls, page: CatalogPage) -> Self:
        return cls(
            items=[CatalogModelRead.from_domain(m) for m in page.items],
            total=page.total,
        )


class RequirementsQuery(ApiModel):
    model_id: str = Field(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", max_length=200)


class WeightFileRead(ApiModel):
    name: str
    size_bytes: int
    format: Literal["safetensors", "gguf", "bin"]

    @classmethod
    def from_domain(cls, file: WeightFile) -> Self:
        return cls.model_validate(file.__dict__)


class ModelRequirementsRead(ApiModel):
    model_id: str
    num_hidden_layers: int | None
    num_key_value_heads: int | None
    head_dim: int | None
    max_position_embeddings: int | None
    gated: bool
    license: str | None
    weight_files: list[WeightFileRead]
    total_parameters: int | None
    active_parameters: int | None
    is_moe: bool
    num_experts: int | None
    experts_per_token: int | None
    fit_status: Literal["available", "unknown"]

    @classmethod
    def from_domain(cls, r: ModelRequirements) -> Self:
        files = [WeightFileRead.from_domain(f) for f in r.weight_files]
        return cls.model_validate(
            r.__dict__ | {"is_moe": r.is_moe, "weight_files": files}
        )
