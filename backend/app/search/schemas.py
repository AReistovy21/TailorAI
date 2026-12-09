"""API shapes of the unified search."""

from typing import Annotated, Literal

from pydantic import ConfigDict, Field, StringConstraints

from app.core.schemas import ApiModel

Query = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)
]


class SearchParams(ApiModel):
    model_config = ConfigDict(extra="ignore")

    q: Query
    scope: Literal["all", "local", "drive"] = "all"
    type: Literal["all", "folder"] = "all"
    limit: int = Field(default=20, ge=1, le=30)


class SearchItem(ApiModel):
    id: str
    name: str
    type: Literal["folder", "file"]
    source: Literal["local", "drive"]
    parent_name: str | None = None
    web_url: str | None = None
    # Text around the match when the hit is inside an md file, not in its name.
    snippet: str | None = None


class SearchResult(ApiModel):
    items: list[SearchItem]
    drive_connected: bool
    drive_error: str | None = None
