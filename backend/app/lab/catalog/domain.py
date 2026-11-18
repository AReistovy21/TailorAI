"""Values the catalog returns."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogModel:
    id: str
    family: str
    downloads: int
    likes: int
    gated: bool
    license: str | None
    last_modified: str | None


@dataclass(frozen=True)
class CatalogPage:
    items: list[CatalogModel]
    total: int


@dataclass(frozen=True)
class WeightFile:
    name: str
    size_bytes: int
    format: str


@dataclass(frozen=True)
class ModelRequirements:
    model_id: str
    num_hidden_layers: int
    num_key_value_heads: int
    head_dim: int
    max_position_embeddings: int
    gated: bool
    license: str | None
    weight_files: list[WeightFile]
    total_parameters: int | None
    active_parameters: int | None
    num_experts: int | None
    experts_per_token: int | None

    @property
    def is_moe(self) -> bool:
        return self.num_experts is not None
