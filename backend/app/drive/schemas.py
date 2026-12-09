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
