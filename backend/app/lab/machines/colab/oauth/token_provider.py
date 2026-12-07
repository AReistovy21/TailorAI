"""Synchronous Colab OAuth access-token provider with caching and refresh lock."""

import asyncio
import logging
import threading
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.hf_token.crypto import TokenCipher
from app.core.provider_credentials import service as credentials
from app.lab.machines.colab.errors import ColabAuthError, ColabUnavailableError
from app.lab.machines.colab.oauth.service import (
    COLAB_PROVIDER_ID,
    GoogleInvalidGrantError,
    GoogleOAuthClient,
    GoogleOAuthError,
)

DEFAULT_EXPIRY_MARGIN_S: float = 60.0
DEFAULT_LOCK_TIMEOUT_S: float = 30.0
DEFAULT_DB_TIMEOUT_S: float = 15.0

logger = logging.getLogger(__name__)


class ColabTokenProvider:
    """Thread-safe sync provider returning short-lived Colab OAuth access tokens.

    Bound to a single `user_id`. Caches the current access token in memory and
    refreshes it using the user's encrypted refresh token shortly before expiry.
    Passes directly into `HttpColabApi(access_token_provider=provider.access_token)`.
    """

    def __init__(
        self,
        user_id: uuid.UUID,
        sessions: async_sessionmaker[AsyncSession],
        cipher: TokenCipher | None,
        oauth_client: GoogleOAuthClient,
        *,
        expiry_margin_s: float = DEFAULT_EXPIRY_MARGIN_S,
        lock_timeout_s: float = DEFAULT_LOCK_TIMEOUT_S,
        db_timeout_s: float = DEFAULT_DB_TIMEOUT_S,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        if expiry_margin_s < 0:
            raise ValueError("expiry_margin_s must be non-negative")
        if lock_timeout_s <= 0 or db_timeout_s <= 0:
            raise ValueError("timeouts must be positive")
        self._user_id = user_id
        self._sessions = sessions
        self._cipher = cipher
        self._oauth_client = oauth_client
        self._expiry_margin_s = expiry_margin_s
        self._lock_timeout_s = lock_timeout_s
        self._db_timeout_s = db_timeout_s
        self._now: Callable[[], datetime] = (
            now if now is not None else lambda: datetime.now(UTC)
        )
        self._lock = threading.Lock()
        self._cached_token: str | None = None
        self._expires_at: datetime | None = None

    def __call__(self) -> str:
        return self.access_token()

    def access_token(self) -> str:
        """Return a valid Colab access token, refreshing under lock when needed."""
        if not self._lock.acquire(timeout=self._lock_timeout_s):
            raise ColabUnavailableError(
                "Timed out waiting for Google Colab token refresh."
            )
        try:
            if self._has_valid_cached_token():
                assert self._cached_token is not None
                return self._cached_token
            return self._refresh_locked()
        finally:
            self._lock.release()

    def invalidate(self) -> None:
        """Drop the cached in-memory access token so the next call refreshes."""
        if not self._lock.acquire(timeout=self._lock_timeout_s):
            return
        try:
            self._cached_token = None
            self._expires_at = None
        finally:
            self._lock.release()

    def _has_valid_cached_token(self) -> bool:
        if self._cached_token is None or self._expires_at is None:
            return False
        refresh_at = self._expires_at - timedelta(seconds=self._expiry_margin_s)
        return self._now() < refresh_at

    def _refresh_locked(self) -> str:
        refresh_token = self._load_refresh_token()
        if not refresh_token:
            self._cached_token = None
            self._expires_at = None
            raise ColabAuthError("not connected")

        try:
            refreshed = self._oauth_client.refresh_access_token(refresh_token)
        except GoogleInvalidGrantError:
            self._cached_token = None
            self._expires_at = None
            logger.warning(
                "Google Colab refresh token rejected for user %s", self._user_id
            )
            # Never delete stored credentials silently; user chooses when to reconnect.
            raise ColabAuthError(
                "Google Colab authorization is no longer valid; reconnect Colab."
            ) from None
        except GoogleOAuthError:
            logger.warning(
                "Transient error refreshing Google Colab token for user %s",
                self._user_id,
            )
            raise ColabUnavailableError(
                "Could not refresh Google Colab access token right now."
            ) from None

        self._cached_token = refreshed.access_token
        self._expires_at = self._now() + timedelta(seconds=refreshed.expires_in)
        return refreshed.access_token

    def _load_refresh_token(self) -> str | None:
        async def _fetch() -> str | None:
            async with self._sessions() as session:
                creds = await credentials.get(
                    session, self._cipher, self._user_id, COLAB_PROVIDER_ID
                )
            if creds is None:
                return None
            token = creds.get("refresh_token")
            return token if isinstance(token, str) and token else None

        async def _bounded() -> str | None:
            return await asyncio.wait_for(_fetch(), timeout=self._db_timeout_s)

        try:
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                return asyncio.run(_bounded())
            pool = ThreadPoolExecutor(max_workers=1)
            try:
                future = pool.submit(asyncio.run, _bounded())
                return future.result(timeout=self._db_timeout_s + 1.0)
            finally:
                pool.shutdown(wait=False, cancel_futures=True)
        except (TimeoutError, SQLAlchemyError, OSError):
            logger.warning(
                "Failed to read Google Colab credentials for user %s", self._user_id
            )
            raise ColabUnavailableError(
                "Could not read Google Colab credentials right now."
            ) from None
