"""API shapes for folders and files."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, StringConstraints

from app.core.schemas import ApiModel, PageQuery

NameStr = Annotated[str, StringConstraints(min_length=1, max_length=100)]


class FileRead(ApiModel):
    """A folder or file; `size` and `sha256` are null for folders."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str
    rel_path: str
    kind: str
    size: int | None
    sha256: str | None
    created_at: datetime
    updated_at: datetime
    hidden: bool = False
    # Own flag or an ancestor folder's; filled by the routes.
    effectively_hidden: bool = False
    # Stored plus folder-derived tags; filled by the list route only.
    tags: list[str] = []


class VisibilityBody(ApiModel):
    hidden: bool


class ListQuery(PageQuery):
    """`?kind=&recursive=` filter the list on top of `limit` and `offset`."""

    kind: Literal["md", "pdf", "image", "folder"] | None = None
    recursive: bool = False
    tag: str | None = Field(default=None, max_length=60)
    visible: bool = False


class FileList(ApiModel):
    items: list[FileRead]
    total: int


class FolderCreate(ApiModel):
    parent_id: uuid.UUID | None = None
    name: NameStr


class DocumentCreate(FolderCreate):
    content: str = Field(default="", max_length=2_000_000)


class RenameBody(ApiModel):
    name: NameStr


class MoveBody(ApiModel):
    """`parentId` null moves to the top level."""

    parent_id: uuid.UUID | None


class ContentBody(ApiModel):
    content: str = Field(max_length=2_000_000)


class TextBody(ApiModel):
    text: str


class VaultNote(ApiModel):
    path: str
    id: uuid.UUID
    kind: str
    ink: str


class VaultSkipped(ApiModel):
    path: str
    reason: str


class VaultResult(ApiModel):
    folders: int
    notes: list[VaultNote]
    skipped: list[VaultSkipped]
