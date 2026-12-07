"""Google Colab OAuth 2.0 flow (PKCE S256) and hardened stdlib Google HTTP client."""

import asyncio
import hmac
import http.client
import json
import logging
import secrets
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Protocol, cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.oauth_providers import GoogleProvider
from app.core.auth.oauth_service import (
    STATE_TTL_SECONDS,
)
from app.core.auth.oauth_service import (
    _challenge as pkce_challenge,
)
from app.core.errors import ServiceUnavailableError
from app.core.hf_token.crypto import TokenCipher
from app.core.provider_credentials import service as credentials
from app.core.sessions import SessionStore
from app.lab.machines.colab.client import _validate_base_url

COLAB_PROVIDER_ID: str = "colab"
# Official Colab REST API scope (https://developers.google.com/colab/api/reference/rest)
COLAB_OAUTH_SCOPE: str = "https://www.googleapis.com/auth/colaboratory"
# Official Google OAuth 2.0 web-server endpoints
GOOGLE_AUTHORIZE_URL: str = GoogleProvider.AUTHORIZE_URL
GOOGLE_TOKEN_URL: str = GoogleProvider.TOKEN_URL
GOOGLE_REVOKE_URL: str = "https://oauth2.googleapis.com/revoke"

DEFAULT_TIMEOUT_S: float = 15.0
MAX_RESPONSE_BYTES: int = 1 * 1024 * 1024
MAX_ERROR_BYTES: int = 64 * 1024
_MAX_STATE_LENGTH: int = 256
_STATE_KEY_PREFIX: str = "colab_oauth_state:"
_STATE_CONSUME_LOCK = threading.Lock()
_AUTH_REJECT_ERRORS: frozenset[str] = frozenset(
    {"invalid_grant", "invalid_client", "unauthorized_client"}
)

logger = logging.getLogger(__name__)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects so OAuth secrets, codes, and tokens never leave their origin."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


class GoogleOAuthError(Exception):
    """Base error for Google OAuth HTTP endpoint failures; never carries secrets."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class GoogleInvalidGrantError(GoogleOAuthError):
    """Google permanently rejected the grant/client credentials (e.g. invalid_grant)."""


class GoogleOAuthUnavailableError(GoogleOAuthError):
    """Google OAuth endpoint could not be reached or returned an unusable response."""


class ColabOAuthFlowError(Exception):
    """Browser consent flow failed; `reason` is a safe internal tag for logging."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class ColabOAuthConfig:
    """OAuth client configuration for Google Colab consent."""

    client_id: str = field(repr=False)
    client_secret: str = field(repr=False)
    authorize_url: str = GOOGLE_AUTHORIZE_URL
    token_url: str = GOOGLE_TOKEN_URL
    revoke_url: str = GOOGLE_REVOKE_URL
    scope: str = COLAB_OAUTH_SCOPE


@dataclass(frozen=True)
class TokenExchangeResult:
    """Tokens returned by Google when trading an authorization code."""

    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    expires_in: int
    scope: str


@dataclass(frozen=True)
class RefreshedToken:
    """Fresh access token returned by Google for a stored refresh token."""

    access_token: str = field(repr=False)
    expires_in: int


class GoogleOAuthClient(Protocol):
    """Minimal Google OAuth 2.0 HTTP surface behind a protocol for local fake tests."""

    def exchange_code(
        self, *, code: str, redirect_uri: str, code_verifier: str
    ) -> TokenExchangeResult:
        """Exchange an authorization code + PKCE verifier for tokens."""
        ...

    def refresh_access_token(self, refresh_token: str) -> RefreshedToken:
        """Mint a fresh access token from a stored refresh token."""
        ...

    def revoke_token(self, token: str) -> None:
        """Revoke a refresh/access token at Google."""
        ...


class UrllibGoogleOAuthClient:
    """Hardened stdlib `urllib` client for Google's OAuth token and revoke endpoints."""

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        *,
        token_url: str = GOOGLE_TOKEN_URL,
        revoke_url: str = GOOGLE_REVOKE_URL,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        max_response_bytes: int = MAX_RESPONSE_BYTES,
        allow_loopback_http: bool = False,
    ) -> None:
        if not client_id.strip() or not client_secret.strip():
            raise ValueError("client_id and client_secret must be non-empty")
        if timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        if max_response_bytes <= 0:
            raise ValueError("max_response_bytes must be positive")
        self._client_id = client_id
        self._client_secret = client_secret
        self._token_url = _validate_base_url(
            token_url, allow_loopback_http=allow_loopback_http
        )
        self._revoke_url = _validate_base_url(
            revoke_url, allow_loopback_http=allow_loopback_http
        )
        self._timeout_s = timeout_s
        self._max_response_bytes = max_response_bytes

    def exchange_code(
        self, *, code: str, redirect_uri: str, code_verifier: str
    ) -> TokenExchangeResult:
        payload = self._post_form_json(
            self._token_url,
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "code_verifier": code_verifier,
            },
            map_invalid_grant=False,
        )
        access_token = _require_token_field(payload, "access_token")
        refresh_token = _require_token_field(payload, "refresh_token")
        expires_in = _require_positive_int(payload, "expires_in")
        raw_scope = payload.get("scope")
        if raw_scope is None:
            scope = ""
        elif isinstance(raw_scope, str):
            scope = _strip_nul(raw_scope).strip()
        else:
            raise GoogleOAuthUnavailableError("invalid_scope")
        return TokenExchangeResult(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in,
            scope=scope,
        )

    def refresh_access_token(self, refresh_token: str) -> RefreshedToken:
        payload = self._post_form_json(
            self._token_url,
            {
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            },
            map_invalid_grant=True,
        )
        access_token = _require_token_field(payload, "access_token")
        expires_in = _require_positive_int(payload, "expires_in")
        return RefreshedToken(access_token=access_token, expires_in=expires_in)

    def revoke_token(self, token: str) -> None:
        # Send token in form body (RFC 7009), never in the URL query string.
        encoded = urllib.parse.urlencode({"token": token}).encode("utf-8")
        request = urllib.request.Request(  # noqa: S310  # validated HTTPS/loopback URL
            self._revoke_url,
            data=encoded,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with _OPENER.open(request, timeout=self._timeout_s) as response:
                _check_content_length(response.headers, self._max_response_bytes)
                _read_bounded(response, self._max_response_bytes)
        except urllib.error.HTTPError as err:
            status = err.code
            err.close()
            logger.warning("Google OAuth revoke failed with HTTP %d", status)
            raise GoogleOAuthUnavailableError(f"revoke_http_{status}") from None
        except (
            urllib.error.URLError,
            http.client.HTTPException,
            TimeoutError,
            OSError,
            ValueError,
        ):
            logger.warning("Google OAuth revoke request failed")
            raise GoogleOAuthUnavailableError("revoke_unavailable") from None

    def _post_form_json(
        self,
        url: str,
        form: dict[str, str],
        *,
        map_invalid_grant: bool,
    ) -> dict[str, object]:
        encoded = urllib.parse.urlencode(form).encode("utf-8")
        request = urllib.request.Request(  # noqa: S310  # validated HTTPS/loopback URL
            url,
            data=encoded,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with _OPENER.open(request, timeout=self._timeout_s) as response:
                _check_content_length(response.headers, self._max_response_bytes)
                raw = _read_bounded(response, self._max_response_bytes)
        except urllib.error.HTTPError as err:
            status = err.code
            err_code = _read_oauth_error_code(err)
            err.close()
            if 300 <= status < 400:
                logger.warning(
                    "Google OAuth endpoint returned redirect HTTP %d", status
                )
                raise GoogleOAuthUnavailableError("redirect_refused") from None
            if map_invalid_grant and (status == 401 or err_code in _AUTH_REJECT_ERRORS):
                logger.warning("Google OAuth refresh rejected (%s)", err_code or status)
                raise GoogleInvalidGrantError(err_code or "invalid_grant") from None
            logger.warning("Google OAuth token endpoint failed with HTTP %d", status)
            raise GoogleOAuthUnavailableError(f"token_http_{status}") from None
        except (
            urllib.error.URLError,
            http.client.HTTPException,
            TimeoutError,
            OSError,
            ValueError,
        ):
            logger.warning("Google OAuth token request failed")
            raise GoogleOAuthUnavailableError("token_unavailable") from None

        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise GoogleOAuthUnavailableError("invalid_json") from None
        if not isinstance(parsed, dict):
            raise GoogleOAuthUnavailableError("invalid_json_type")
        return cast(dict[str, object], parsed)


def _strip_nul(text: str) -> str:
    """Remove NUL characters so stored Postgres text never fails encoding checks."""
    return text.replace("\x00", "")


def _require_token_field(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value or "\x00" in value:
        raise GoogleOAuthError(f"missing_or_invalid_{key}")
    return value


def _require_positive_int(payload: dict[str, object], key: str) -> int:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise GoogleOAuthUnavailableError(f"invalid_{key}")
    return value


def _check_content_length(headers: http.client.HTTPMessage, max_bytes: int) -> None:
    raw_len = headers.get("Content-Length")
    if raw_len is None:
        return
    try:
        length = int(raw_len.strip())
    except ValueError:
        raise GoogleOAuthUnavailableError("invalid_content_length") from None
    if length < 0 or length > max_bytes:
        raise GoogleOAuthUnavailableError("response_too_large")


def _read_bounded(resp: http.client.HTTPResponse, max_bytes: int) -> bytes:
    data: bytes = resp.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise GoogleOAuthUnavailableError("response_too_large")
    return data


def _read_oauth_error_code(err: urllib.error.HTTPError) -> str | None:
    try:
        raw = err.read(MAX_ERROR_BYTES + 1)
    except OSError:
        return None
    if not raw or len(raw) > MAX_ERROR_BYTES:
        return None
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(parsed, dict):
        return None
    code = parsed.get("error")
    return code if isinstance(code, str) else None


def _state_key(state: str) -> str:
    return f"{_STATE_KEY_PREFIX}{state}"


def _utc_now(now: Callable[[], datetime] | None) -> datetime:
    return now() if now is not None else datetime.now(UTC)


def start_colab_oauth(
    store: SessionStore,
    config: ColabOAuthConfig,
    user_id: uuid.UUID,
    redirect_uri: str,
    *,
    now: Callable[[], datetime] | None = None,
) -> str:
    """Create a single-use state + PKCE verifier bound to `user_id`."""
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    expires_at = (_utc_now(now) + timedelta(seconds=STATE_TTL_SECONDS)).timestamp()
    payload = json.dumps(
        {"user_id": str(user_id), "verifier": verifier, "expires_at": expires_at}
    )
    store.set(_state_key(state), payload, STATE_TTL_SECONDS)
    params = {
        "client_id": config.client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": config.scope,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
        "code_challenge": pkce_challenge(verifier),
        "code_challenge_method": "S256",
    }
    return f"{config.authorize_url}?{urllib.parse.urlencode(params)}"


def _consume_state(
    store: SessionStore,
    state: str | None,
    user_id: uuid.UUID,
    *,
    now: Callable[[], datetime] | None = None,
) -> str:
    """Validate and consume one-time state bound to `user_id`; return PKCE verifier."""
    if (
        not state
        or len(state) > _MAX_STATE_LENGTH
        or any(ord(ch) < 0x20 for ch in state)
    ):
        raise ColabOAuthFlowError("invalid_state")
    key = _state_key(state)
    with _STATE_CONSUME_LOCK:
        raw = store.get(key)
        store.delete(key)
    if raw is None:
        raise ColabOAuthFlowError("invalid_state")
    try:
        saved = json.loads(raw)
    except ValueError:
        raise ColabOAuthFlowError("invalid_state") from None
    if not isinstance(saved, dict):
        raise ColabOAuthFlowError("invalid_state")

    saved_user_id = saved.get("user_id")
    verifier = saved.get("verifier")
    expires_at = saved.get("expires_at")
    if (
        not isinstance(saved_user_id, str)
        or not isinstance(verifier, str)
        or not verifier
        or isinstance(expires_at, bool)
        or not isinstance(expires_at, int | float)
    ):
        raise ColabOAuthFlowError("invalid_state")
    if _utc_now(now).timestamp() >= float(expires_at):
        raise ColabOAuthFlowError("expired_state")
    if not hmac.compare_digest(saved_user_id.encode(), str(user_id).encode()):
        raise ColabOAuthFlowError("user_mismatch")
    return verifier


async def finish_colab_oauth(
    session: AsyncSession,
    store: SessionStore,
    cipher: TokenCipher | None,
    oauth_client: GoogleOAuthClient,
    user_id: uuid.UUID,
    redirect_uri: str,
    *,
    code: str | None,
    state: str | None,
    provider_error: str | None,
    required_scope: str = COLAB_OAUTH_SCOPE,
    now: Callable[[], datetime] | None = None,
) -> None:
    """Validate state, exchange code at Google, and store encrypted refresh token."""
    verifier = _consume_state(store, state, user_id, now=now)
    if provider_error or not code or not code.strip() or "\x00" in code:
        raise ColabOAuthFlowError("provider_error")
    try:
        saving_cipher = credentials.require_cipher(cipher)
    except ServiceUnavailableError as err:
        raise ColabOAuthFlowError("storage_unavailable") from err
    try:
        exchanged = await asyncio.to_thread(
            oauth_client.exchange_code,
            code=code,
            redirect_uri=redirect_uri,
            code_verifier=verifier,
        )
    except GoogleOAuthError as err:
        raise ColabOAuthFlowError("exchange_failed") from err

    granted_scope = _strip_nul(exchanged.scope).strip()
    if granted_scope and required_scope not in granted_scope.split():
        raise ColabOAuthFlowError("scope_mismatch")
    stored_scope = granted_scope or _strip_nul(required_scope)
    await credentials.save(
        session,
        saving_cipher,
        user_id,
        COLAB_PROVIDER_ID,
        {"refresh_token": exchanged.refresh_token, "scope": stored_scope},
    )


async def is_colab_connected(
    session: AsyncSession, cipher: TokenCipher | None, user_id: uuid.UUID
) -> bool:
    """True when this user has a decryptable Colab refresh token stored."""
    creds = await credentials.get(session, cipher, user_id, COLAB_PROVIDER_ID)
    if creds is None:
        return False
    token = creds.get("refresh_token")
    return isinstance(token, str) and bool(token)


async def disconnect_colab(
    session: AsyncSession,
    cipher: TokenCipher | None,
    oauth_client: GoogleOAuthClient,
    user_id: uuid.UUID,
) -> None:
    """Best-effort revoke at Google, then delete stored Colab credentials."""
    creds = await credentials.get(session, cipher, user_id, COLAB_PROVIDER_ID)
    refresh_token = creds.get("refresh_token") if creds is not None else None
    if isinstance(refresh_token, str) and refresh_token:
        try:
            await asyncio.to_thread(oauth_client.revoke_token, refresh_token)
        except GoogleOAuthError:
            logger.warning(
                "Colab OAuth revocation failed for user %s; deleting local credentials",
                user_id,
            )
    await credentials.delete_credentials(session, user_id, COLAB_PROVIDER_ID)
