"""API shapes of the Drive feature."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import StringConstraints

from app.core.schemas import ApiModel


class FolderRef(ApiModel):
    drive_id: str
    name: str
    target_folder_id: uuid.UUID | None


class DriveStatus(ApiModel):
    configured: bool
    connected: bool
    account_email: str | None = None
    folder: FolderRef | None = None
    last_sync_at: datetime | None = None
    can_edit: bool = False


class AuthUrl(ApiModel):
    authorization_url: str


class FolderItem(ApiModel):
    id: str
    name: str


class FolderPage(ApiModel):
    items: list[FolderItem]
    next_page_token: str | None


class FolderPick(ApiModel):
    drive_id: str
    name: Annotated[str, StringConstraints(min_length=1, max_length=500)]


class JobRef(ApiModel):
    job_id: uuid.UUID


class DriveEntry(ApiModel):
    id: str
    name: str
    kind: str
    mime_type: str
    size: int | None
    modified_time: datetime | None
    can_edit: bool
    web_url: str | None


class DriveBrowsePage(ApiModel):
    items: list[DriveEntry]
    next_page_token: str | None


class DrivePathItem(ApiModel):
    id: str
    name: str


class DriveFileDetail(ApiModel):
    entry: DriveEntry
    path: list[DrivePathItem]


class DriveText(ApiModel):
    text: str
    version: str
    kind: str
    can_edit: bool


class DriveTextSave(ApiModel):
    text: str
    base_version: str


class DriveSaved(ApiModel):
    version: str
    modified_time: datetime | None


class VaultImportBody(ApiModel):
    folder_id: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    parent_id: uuid.UUID | None = None
