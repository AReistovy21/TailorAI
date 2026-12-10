"""Sign in with Google or GitHub: the state, the code exchange and account linking."""

import asyncio
import base64
import hashlib
import hmac
import json
import secrets
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.models import Identity, User
from app.core.auth.oauth_providers import OAuthError, OAuthProfile, OAuthProvider
from app.core.auth.service import get_user_by_email, get_user_by_id
from app.core.auth.stores import LoginStore
from app.core.security import hash_password
from app.core.sessions import create_session
from app.files import sharing

STATE_TTL_SECONDS = 10 * 60


class OAuthFlowError(Exception):
    """The sign-in cannot go on; `code` is what the login page shows."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _state_key(state: str) -> str:
    return f"oauth_state:{state}"


def challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def start_oauth(
    store: LoginStore, provider: OAuthProvider, name: str, redirect_uri: str
) -> tuple[str, str]:
    """Save a fresh state and PKCE verifier; return the consent URL and state."""
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    value = json.dumps({"provider": name, "verifier": verifier})
    store.set(_state_key(state), value, STATE_TTL_SECONDS)
    return provider.authorization_url(redirect_uri, state, challenge(verifier)), state


def _take_verifier(
    store: LoginStore, name: str, state: str | None, cookie_state: str | None
) -> str:
    """The PKCE verifier of this state; the state works once, in the same browser."""
    if not state or not cookie_state:
        raise OAuthFlowError("oauth_state_invalid")
    if not hmac.compare_digest(state.encode(), cookie_state.encode()):
        raise OAuthFlowError("oauth_state_invalid")
    raw = store.get(_state_key(state))
    # shortcut: get then delete is not atomic; the cookie ties the state to one browser.
    store.delete(_state_key(state))
    if raw is None:
        raise OAuthFlowError("oauth_state_invalid")
    saved = json.loads(raw)
    if not isinstance(saved, dict) or saved.get("provider") != name:
        raise OAuthFlowError("oauth_state_invalid")
    verifier = saved.get("verifier")
    if not isinstance(verifier, str):
        raise OAuthFlowError("oauth_state_invalid")
    return verifier


async def finish_oauth(
    session: AsyncSession,
    store: LoginStore,
    provider: OAuthProvider,
    name: str,
    redirect_uri: str,
    *,
    code: str | None,
    state: str | None,
    cookie_state: str | None,
    provider_error: str | None,
    requires_approval: bool = False,
    on_pending: Callable[[str], None] | None = None,
) -> tuple[User, str]:
    """Check the state, read the profile and sign the matching account in."""
    verifier = _take_verifier(store, name, state, cookie_state)
    if provider_error or not code:
        raise OAuthFlowError("oauth_failed")
    try:
        profile = await asyncio.to_thread(
            provider.fetch_profile, code, redirect_uri, verifier
        )
    except OAuthError as error:
        raise OAuthFlowError("oauth_failed") from error
    user = await _account_for(session, name, profile)
    if requires_approval and user.approved_at is None:
        if on_pending:
            on_pending(user.email)
        raise OAuthFlowError("pending_approval")
    return user, create_session(store, user.id)


async def _account_for(
    session: AsyncSession, provider: str, profile: OAuthProfile
) -> User:
    identity = await session.scalar(
        select(Identity).where(
            Identity.provider == provider, Identity.subject == profile.subject
        )
    )
    if identity is not None:
        user = await get_user_by_id(session, identity.user_id)
        if user is None:
            raise OAuthFlowError("oauth_failed")
        return user
    if not profile.email_verified:
        raise OAuthFlowError("oauth_email_unverified")
    user = await get_user_by_email(session, profile.email)
    if user is None:
        user = User(
            email=profile.email,
            password_hash=_unusable_hash(),
            email_verified_at=datetime.now(UTC),
        )
        session.add(user)
    elif user.email_verified_at is None:
        # Whoever pre-registered this email with a password must not keep access.
        user.password_hash = _unusable_hash()
        user.email_verified_at = datetime.now(UTC)
    await session.flush()
    session.add(Identity(user_id=user.id, provider=provider, subject=profile.subject))
    await sharing.convert_invites(session, user)
    try:
        await session.commit()
    except IntegrityError as error:
        raise OAuthFlowError("oauth_failed") from error
    await session.refresh(user)
    return user


def _unusable_hash() -> str:
    """Hash of a password nobody knows: sign-in only through a provider."""
    return hash_password(secrets.token_urlsafe(32))
