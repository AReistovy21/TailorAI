"""Connect Google Calendar and push study events to it. Owner-scoped, one way."""

import asyncio
import uuid
from datetime import date

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.stores import LoginStore
from app.core.crypto import TokenCipher
from app.core.errors import ConflictError, DomainError
from app.core.provider_credentials import service as credentials
from app.drive import client as drive_client
from app.drive import service as drive_service
from app.drive.client import DriveConfig, DriveHttp, DriveHttpError
from app.gcal import client
from app.gcal.schemas import CalendarStatus, SyncResult
from app.study.models import StudyEvent

PURPOSE = "calendar"
_PROVIDER_ID = "google_calendar"
_GONE = (404, 410)
_SYNC_LIMIT = 200  # one request, one blocking Google call per event


class CalendarApiError(DomainError):
    status = 502


def _flow_error(code: str) -> DomainError:
    return DomainError(code, "The Google Calendar connection could not be completed")


def start_connect(
    store: LoginStore, config: DriveConfig, user_id: uuid.UUID
) -> tuple[str, str]:
    return drive_service.start_connect(store, config, user_id, PURPOSE, client.SCOPE)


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
    verifier = drive_service.take_verifier(store, user_id, state, cookie_state, PURPOSE)
    if provider_error:
        raise _flow_error("calendar_consent_denied")
    failed = _flow_error("calendar_token_exchange_failed")
    if not code:
        raise failed
    try:
        tokens = await asyncio.to_thread(
            drive_client.exchange_code, http, config, code, verifier
        )
        scope = tokens.get("scope")
        if not isinstance(scope, str) or client.CALENDAR_SCOPE not in scope.split():
            raise _flow_error("calendar_scope_missing")
        refresh, access = tokens.get("refresh_token"), tokens.get("access_token")
        if not isinstance(refresh, str) or not isinstance(access, str):
            raise failed
        email = await asyncio.to_thread(drive_client.account_email, http, access)
    except DriveHttpError:
        raise failed from None
    await credentials.save(
        session,
        credentials.require_cipher(cipher),
        user_id,
        _PROVIDER_ID,
        {"refreshToken": refresh, "accountEmail": email or "", "scope": scope},
    )


async def status(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    configured: bool,
) -> CalendarStatus:
    saved = (
        await credentials.get(session, cipher, user_id, _PROVIDER_ID)
        if configured
        else None
    )
    if saved is None:
        return CalendarStatus(configured=configured, connected=False)
    return CalendarStatus(
        configured=True,
        connected=True,
        account_email=saved.get("accountEmail") or None,
    )


async def access_token(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
) -> str:
    """A fresh access token; kept in memory only, never stored."""
    saved = await credentials.get(session, cipher, user_id, _PROVIDER_ID)
    refresh = saved.get("refreshToken") if saved else None
    if not refresh:
        raise ConflictError(
            "calendar_not_connected", "Google Calendar is not connected"
        )
    try:
        return await asyncio.to_thread(
            drive_client.refresh_access_token, http, config, refresh
        )
    except DriveHttpError as error:
        if error.error != "invalid_grant":
            raise CalendarApiError(
                "calendar_api_error", "Google Calendar did not answer"
            ) from None
    await credentials.delete_credentials(session, user_id, _PROVIDER_ID)
    raise ConflictError("calendar_token_revoked", "Google Calendar access was revoked")


async def disconnect(
    session: AsyncSession,
    cipher: TokenCipher | None,
    http: DriveHttp,
    user_id: uuid.UUID,
) -> None:
    saved = await credentials.get(session, cipher, user_id, _PROVIDER_ID)
    if saved and saved.get("refreshToken"):
        try:
            await asyncio.to_thread(drive_client.revoke, http, saved["refreshToken"])
        except DriveHttpError:
            pass  # best effort: the local copy is deleted either way
    await session.execute(
        update(StudyEvent)
        .where(StudyEvent.user_id == user_id)
        .values(google_event_id=None)
    )
    await credentials.delete_credentials(session, user_id, _PROVIDER_ID)  # commits


async def _upsert(
    session: AsyncSession, http: DriveHttp, access: str, event: StudyEvent
) -> bool:
    """Create or update one event on Google. False if Google no longer has it."""
    body = client.event_body(event.title, event.date, event.time, event.note)
    known = event.google_event_id
    try:
        if known is None:
            answer = await asyncio.to_thread(
                http.send_json, "POST", client.event_url(), access, body
            )
            new_id = answer.get("id")
            if not isinstance(new_id, str) or not client.EVENT_ID.fullmatch(new_id):
                raise DriveHttpError(0, None)
            event.google_event_id = new_id
        else:
            await asyncio.to_thread(
                http.send_json, "PATCH", client.event_url(known), access, body
            )
    except DriveHttpError as error:
        if known is not None and error.status in _GONE:
            event.google_event_id = None
            await session.commit()
            return False
        raise
    await session.commit()
    return True


async def push_event(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig | None,
    http: DriveHttp,
    user_id: uuid.UUID,
    event: StudyEvent,
) -> None:
    """Best effort after a create or patch: never raises, silent if not connected."""
    if config is None or event.user_id != user_id:
        return
    try:
        if not await credentials.exists(session, user_id, _PROVIDER_ID):
            return
        access = await access_token(session, cipher, config, http, user_id)
        await _upsert(session, http, access, event)
    except Exception:  # noqa: BLE001  # best effort: a push never fails the request
        return


async def drop_event(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig | None,
    http: DriveHttp,
    user_id: uuid.UUID,
    google_event_id: str | None,
) -> None:
    """Best effort after a delete: remove the Google copy."""
    if config is None or google_event_id is None:
        return
    try:
        if not await credentials.exists(session, user_id, _PROVIDER_ID):
            return
        access = await access_token(session, cipher, config, http, user_id)
        await asyncio.to_thread(
            http.send_json, "DELETE", client.event_url(google_event_id), access, None
        )
    except Exception:  # noqa: BLE001  # best effort: a push never fails the request
        return


async def sync(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig,
    http: DriveHttp,
    user_id: uuid.UUID,
) -> SyncResult:
    """Push (or update) the user's events dated today or later."""
    access = await access_token(session, cipher, config, http, user_id)
    rows = await session.scalars(
        select(StudyEvent)
        .where(StudyEvent.user_id == user_id, StudyEvent.date >= date.today())
        .order_by(StudyEvent.date, StudyEvent.created_at)
        .limit(_SYNC_LIMIT)
    )
    pushed = failed = 0
    for event in list(rows):
        try:
            ok = await _upsert(session, http, access, event)
        except (DriveHttpError, ValueError):
            ok = False
        pushed, failed = (pushed + 1, failed) if ok else (pushed, failed + 1)
    return SyncResult(pushed=pushed, failed=failed)
