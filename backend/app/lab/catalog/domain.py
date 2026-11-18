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
