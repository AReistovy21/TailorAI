"""Connect a user's Google Drive, choose a folder, start a sync. Owner-scoped."""

import asyncio
import hmac
import json
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.oauth_service import STATE_TTL_SECONDS, challenge
from app.core.auth.stores import LoginStore
from app.core.crypto import TokenCipher
from app.core.errors import ConflictError, DomainError, UnprocessableError
from app.core.jobs.models import Job, JobStatus
from app.core.jobs.runner import JobRunner
from app.core.provider_credentials import service as credentials
from app.drive import client
from app.drive.client import DriveConfig, DriveHttp, DriveHttpError
from app.drive.models import DriveFile, DriveSync
from app.drive.names import sanitize_name
from app.drive.schemas import DriveStatus, FolderItem, FolderPage, FolderRef
from app.files import service as files
from app.files.models import FileEntry

JOB_KIND = "drive_sync"
_PROVIDER_ID = "google_drive"
_LIVE = (JobStatus.QUEUED, JobStatus.RUNNING)
_SUBMIT_GRACE = timedelta(seconds=30)


class DriveApiError(DomainError):
    status = 502


def _state_key(state: str, purpose: str) -> str:
    return f"{purpose}_state:{state}"


def _flow_error(code: str) -> DomainError:
    return DomainError(code, "The Google Drive connection could not be completed")


def start_connect(
    store: LoginStore,
    config: DriveConfig,
    user_id: uuid.UUID,
    purpose: str = "drive",
    scope: str = client.SCOPE,
) -> tuple[str, str]:
    """Save a one-use state with the user and the PKCE verifier; the consent URL."""
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    value = json.dumps({"userId": str(user_id), "verifier": verifier})
    store.set(_state_key(state, purpose), value, STATE_TTL_SECONDS)
    url = client.authorization_url(config, state, challenge(verifier), scope)
    return url, state


def take_verifier(
    store: LoginStore,
    user_id: uuid.UUID,
    state: str | None,
    cookie: str | None,
    purpose: str = "drive",
) -> str:
    invalid = _flow_error(f"{purpose}_state_invalid")
    if (
        not state
        or not cookie
        or not hmac.compare_digest(state.encode(), cookie.encode())
    ):
        raise invalid
    raw = store.get(_state_key(state, purpose))
    # shortcut: get then delete is not atomic; the cookie ties the state to one browser.
    store.delete(_state_key(state, purpose))
    saved = json.loads(raw) if raw else None
    if not isinstance(saved, dict) or not isinstance(saved.get("verifier"), str):
        raise invalid
    if not hmac.compare_digest(
        str(saved.get("userId")).encode(), str(user_id).encode()
    ):
        raise invalid
    return str(saved["verifier"])


async def finish_connect(
    session: AsyncSession,
    store: LoginStore,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
    *,
    code: str | None,
    state: str | None,
    cookie_state: str | None,
    provider_error: str | None,
) -> None:
    verifier = take_verifier(store, user_id, state, cookie_state)
    if provider_error:
        raise _flow_error("drive_consent_denied")
    failed = _flow_error("drive_token_exchange_failed")
    if not code:
        raise failed
    try:
        tokens = await asyncio.to_thread(
            client.exchange_code, http, config, code, verifier
        )
        scope = tokens.get("scope")
        if not isinstance(scope, str) or not {
            client.DRIVE_SCOPE,
            client.READONLY_SCOPE,
        } & set(scope.split()):
            raise _flow_error("drive_scope_missing")
        refresh, access = tokens.get("refresh_token"), tokens.get("access_token")
        if not isinstance(refresh, str) or not isinstance(access, str):
            raise failed
        email = await asyncio.to_thread(client.account_email, http, access)
    except DriveHttpError:
        raise failed from None
    await credentials.save(
        session,
        credentials.require_cipher(cipher),
        user_id,
        _PROVIDER_ID,
        {"refreshToken": refresh, "accountEmail": email or "", "scope": scope},
    )


async def _credentials(
    session: AsyncSession, cipher: TokenCipher | None, user_id: uuid.UUID
) -> dict[str, str] | None:
    return await credentials.get(session, cipher, user_id, _PROVIDER_ID)


async def has_credentials(session: AsyncSession, user_id: uuid.UUID) -> bool:
    """Whether a Drive connection is still saved (used by the running sync)."""
    return await credentials.exists(session, user_id, _PROVIDER_ID)


async def access_token(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
) -> str:
    """A fresh access token; kept in memory only, never stored."""
    saved = await _credentials(session, cipher, user_id)
    refresh = saved.get("refreshToken") if saved else None
    if not refresh:
        raise ConflictError("drive_not_connected", "Google Drive is not connected")
    try:
        return await asyncio.to_thread(
            client.refresh_access_token, http, config, refresh
        )
    except DriveHttpError as error:
        if error.error != "invalid_grant":
            raise DriveApiError(
                "drive_api_error", "Google Drive did not answer"
            ) from None
    await credentials.delete_credentials(session, user_id, _PROVIDER_ID)
    raise ConflictError("drive_token_revoked", "Google Drive access was revoked")


async def status(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    configured: bool,
) -> DriveStatus:
    saved = await _credentials(session, cipher, user_id) if configured else None
    if saved is None:
        return DriveStatus(configured=configured, connected=False)
    row = await session.get(DriveSync, user_id)
    folder = (
        None
        if row is None
        else FolderRef(
            drive_id=row.drive_folder_id,
            name=row.drive_folder_name,
            target_folder_id=row.target_folder_id,
        )
    )
    return DriveStatus(
        configured=True,
        connected=True,
        account_email=saved.get("accountEmail") or None,
        folder=folder,
        last_sync_at=row.last_sync_at if row else None,
        can_edit=can_write(saved),
    )


async def write_access(
    session: AsyncSession, cipher: TokenCipher | None, user_id: uuid.UUID
) -> bool:
    saved = await _credentials(session, cipher, user_id)
    return can_write(saved) if saved else False


def can_write(saved: dict[str, str]) -> bool:
    """The granted scope is the full drive scope (older connections: read only)."""
    return client.DRIVE_SCOPE in saved.get("scope", "").split()


def _check_id(drive_id: str) -> str:
    if drive_id != "root" and not client.DRIVE_ID.fullmatch(drive_id):
        raise UnprocessableError("invalid_drive_id", "That is not a Drive id")
    return drive_id


async def list_folders(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
    parent: str | None,
    page_token: str | None,
) -> FolderPage:
    parent_id = _check_id(parent or "root")
    if page_token is not None and len(page_token) > 2000:
        raise UnprocessableError("invalid_page_token", "The page token is too long")
    token = await access_token(session, cipher, config, http, user_id)
    try:
        items, nxt = await asyncio.to_thread(
            client.list_children, http, token, parent_id, page_token, True
        )
    except DriveHttpError:
        raise DriveApiError("drive_api_error", "Google Drive did not answer") from None
    return FolderPage(
        items=[FolderItem(id=i["id"], name=i.get("name", "")) for i in items],
        next_page_token=nxt,
    )


async def _new_app_folder(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, drive_name: str
) -> FileEntry:
    base = (sanitize_name(drive_name) or "Google Drive")[:90]
    for n in range(100):
        try:
            return await files.create_folder(
                session, user_id, data_dir, None, base if n == 0 else f"{base}-{n}"
            )
        except ConflictError:
            continue
    raise ConflictError("name_taken", "Could not find a free folder name")


async def pick_folder(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    data_dir: Path,
    drive_id: str,
    drive_name: str,
) -> None:
    if drive_id == "root" or not client.DRIVE_ID.fullmatch(drive_id):
        raise UnprocessableError("invalid_drive_id", "That is not a Drive id")
    if await _credentials(session, cipher, user_id) is None:
        raise ConflictError("drive_not_connected", "Google Drive is not connected")
    entry = await _new_app_folder(session, user_id, data_dir, drive_name)
    row = await session.get(DriveSync, user_id)
    if row is None:
        row = DriveSync(user_id=user_id, drive_folder_id=drive_id, drive_folder_name="")
        session.add(row)
    row.drive_folder_id, row.drive_folder_name = drive_id, drive_name[:500]
    row.target_folder_id, row.last_sync_at = entry.id, None
    # A new folder starts a new mapping: old rows point into the old app folder.
    await session.execute(delete(DriveFile).where(DriveFile.user_id == user_id))
    await session.commit()


async def disconnect(
    session: AsyncSession,
    cipher: TokenCipher | None,
    http: DriveHttp,
    user_id: uuid.UUID,
) -> None:
    saved = await _credentials(session, cipher, user_id)
    if saved and saved.get("refreshToken"):
        try:
            await asyncio.to_thread(client.revoke, http, saved["refreshToken"])
        except DriveHttpError:
            pass  # best effort: the local copy is deleted either way
    await session.execute(
        update(Job)
        .where(Job.owner_id == user_id, Job.kind == JOB_KIND, Job.status.in_(_LIVE))
        .values(status=JobStatus.CANCELLED)
    )
    await session.execute(delete(DriveFile).where(DriveFile.user_id == user_id))
    await session.execute(delete(DriveSync).where(DriveSync.user_id == user_id))
    await credentials.delete_credentials(session, user_id, _PROVIDER_ID)


async def new_sync_job(
    session: AsyncSession,
    cipher: TokenCipher | None,
    runner: JobRunner,
    user_id: uuid.UUID,
) -> Job:
    """Check the preconditions and store a queued job; the caller submits it."""
    if await _credentials(session, cipher, user_id) is None:
        raise ConflictError("drive_not_connected", "Google Drive is not connected")
    # The row lock makes two starts of one user take turns: the second one sees
    # the first one's job.
    row = await session.scalar(
        select(DriveSync).where(DriveSync.user_id == user_id).with_for_update()
    )
    if row is None or row.target_folder_id is None:
        raise ConflictError("drive_no_folder", "Choose a Drive folder first")
    live = await session.execute(
        select(Job.id, Job.status, Job.created_at).where(
            Job.owner_id == user_id, Job.kind == JOB_KIND, Job.status.in_(_LIVE)
        )
    )
    # A queued job is not "active" until the route submits it: count a fresh one.
    fresh = datetime.now(UTC) - _SUBMIT_GRACE
    if any(
        runner.is_active(job_id) or (status == JobStatus.QUEUED and created > fresh)
        for job_id, status, created in live
    ):
        raise ConflictError("drive_sync_running", "A sync is already running")
    job = Job(owner_id=user_id, kind=JOB_KIND)
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return job


@dataclass(frozen=True)
class DriveHit:
    id: str
    name: str
    is_folder: bool
    web_url: str | None


_WEB_HOSTS = frozenset({"drive.google.com", "docs.google.com"})


def _safe_web_url(url: str | None) -> str | None:
    """The link only if it is https on a Google Drive or Docs host."""
    if not url:
        return None
    parts = urlsplit(url)
    return url if parts.scheme == "https" and parts.hostname in _WEB_HOSTS else None


async def search(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
    query: str,
    folders_only: bool,
    limit: int,
) -> list[DriveHit]:
    token = await access_token(session, cipher, config, http, user_id)
    try:
        items = await asyncio.to_thread(
            client.search_files, http, token, query, folders_only, limit
        )
    except DriveHttpError:
        raise DriveApiError("drive_api_error", "Google Drive did not answer") from None
    return [
        DriveHit(
            id=i["id"],
            name=i.get("name", ""),
            is_folder=i.get("mimeType") == client.FOLDER_MIME,
            web_url=_safe_web_url(i.get("webViewLink")),
        )
        for i in items
    ]
