"""2FA TOTP, admin 2FA policy, GitHub OAuth, and Enterprise SSO services."""

import secrets
import uuid
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    ConflictError,
    NotAuthenticatedError,
    NotFoundError,
    PermissionDeniedError,
)
from app.core.security import hash_password
from app.core.sessions import SessionStore, create_session
from app.core.settings import Settings
from app.core.totp import (
    build_otpauth_uri,
    generate_totp_secret,
    verify_totp_code,
)
from app.suite.privacy.service import record_auth_event
from app.suite.roles.catalogue import ADMIN_ROLE
from app.suite.roles.models import Role
from app.suite.users import service as users
from app.suite.users.models import Group, User

DEFAULT_EXTERNAL_ROLE = "software_engineer"


@dataclass(frozen=True)
class ExternalIdentity:
    """Verified identity returned by GitHub OAuth or Enterprise SSO."""

    email: str
    subject: str
    groups: tuple[str, ...] = ()


class GitHubOAuthClient(Protocol):
    """Exchange an OAuth authorization code for a verified GitHub identity."""

    def exchange_code(self, code: str) -> ExternalIdentity | None: ...


class SsoVerifier(Protocol):
    """Verify a SAML 2.0 / OIDC assertion token and return identity + groups."""

    def verify_assertion(self, assertion_token: str) -> ExternalIdentity | None: ...


async def get_totp_status(
    session: AsyncSession, user_id: uuid.UUID, settings: Settings
) -> tuple[bool, bool, bool]:
    """Return (enabled, required, air_gapped) for `user_id`."""
    user = await users.get_active_user_with_access(session, user_id)
    if user is None:
        raise NotFoundError("user_not_found", "User not found")
    required = (
        user.role.name == ADMIN_ROLE
        and settings.require_admin_2fa
        and not settings.air_gapped
    )
    return user.totp_enabled, required, settings.air_gapped


async def setup_totp(
    session: AsyncSession, user_id: uuid.UUID, settings: Settings
) -> tuple[str, str]:
    """Generate and store a pending TOTP secret; return (secret, otpauth_uri)."""
    if settings.air_gapped:
        raise PermissionDeniedError(
            "air_gapped_mode",
            "External or 2FA TOTP setup is disabled in air-gapped mode",
        )
    user = await users.get_active_user_with_access(session, user_id)
    if user is None:
        raise NotFoundError("user_not_found", "User not found")
    secret = generate_totp_secret()
    user.totp_secret = secret
    user.totp_enabled = False
    await session.commit()
    return secret, build_otpauth_uri(secret, user.email)


async def verify_and_enable_totp(
    session: AsyncSession, user_id: uuid.UUID, code: str, settings: Settings
) -> None:
    """Verify a 6-digit TOTP code against the pending secret and enable 2FA."""
    if settings.air_gapped:
        raise PermissionDeniedError(
            "air_gapped_mode", "2FA TOTP is disabled in air-gapped mode"
        )
    user = await users.get_active_user_with_access(session, user_id)
    if user is None:
        raise NotFoundError("user_not_found", "User not found")
    if not user.totp_secret:
        raise ConflictError("totp_not_setup", "Start 2FA setup first")
    if not verify_totp_code(user.totp_secret, code):
        raise NotAuthenticatedError("invalid_totp", "Invalid 2FA code")
    user.totp_enabled = True
    await session.commit()


async def disable_totp(
    session: AsyncSession, user_id: uuid.UUID, code: str, settings: Settings
) -> None:
    """Disable 2FA TOTP unless mandatory for admin in non-air-gapped mode."""
    user = await users.get_active_user_with_access(session, user_id)
    if user is None:
        raise NotFoundError("user_not_found", "User not found")
    if (
        user.role.name == ADMIN_ROLE
        and settings.require_admin_2fa
        and not settings.air_gapped
    ):
        raise ConflictError(
            "admin_2fa_required",
            "2FA is mandatory for admin accounts when not air-gapped",
        )
    if not user.totp_enabled or not user.totp_secret:
        raise ConflictError("totp_not_enabled", "2FA is not enabled")
    if not verify_totp_code(user.totp_secret, code):
        raise NotAuthenticatedError("invalid_totp", "Invalid 2FA code")
    user.totp_enabled = False
    user.totp_secret = None
    await session.commit()


async def login_with_github(
    session: AsyncSession,
    store: SessionStore,
    client: GitHubOAuthClient | None,
    code: str,
    ip: str,
    settings: Settings,
) -> tuple[User, str]:
    """Authenticate or provision a Suite user via GitHub OAuth."""
    if settings.air_gapped:
        raise PermissionDeniedError(
            "air_gapped_mode", "GitHub OAuth is disabled in air-gapped mode"
        )
    if client is None:
        raise ConflictError("oauth_not_configured", "GitHub OAuth is not configured")
    identity = client.exchange_code(code)
    if identity is None:
        raise NotAuthenticatedError("oauth_failed", "Invalid GitHub OAuth code")
    return await _complete_external_login(
        session, store, identity, provider="github", ip=ip, sync_groups=False
    )


async def login_with_sso(
    session: AsyncSession,
    store: SessionStore,
    verifier: SsoVerifier | None,
    assertion_token: str,
    ip: str,
    settings: Settings,
) -> tuple[User, str]:
    """Authenticate or provision a Suite user via Enterprise SSO (SAML/OIDC)."""
    if settings.air_gapped:
        raise PermissionDeniedError(
            "air_gapped_mode", "Enterprise SSO is disabled in air-gapped mode"
        )
    if verifier is None:
        raise ConflictError("sso_not_configured", "Enterprise SSO is not configured")
    identity = verifier.verify_assertion(assertion_token)
    if identity is None:
        raise NotAuthenticatedError("sso_failed", "Invalid SSO assertion")
    return await _complete_external_login(
        session, store, identity, provider="sso", ip=ip, sync_groups=True
    )


async def _complete_external_login(
    session: AsyncSession,
    store: SessionStore,
    identity: ExternalIdentity,
    *,
    provider: str,
    ip: str,
    sync_groups: bool,
) -> tuple[User, str]:
    user = await users.get_user_by_email(session, identity.email)
    if user is None:
        role = await session.scalar(
            select(Role).where(Role.name == DEFAULT_EXTERNAL_ROLE)
        )
        if role is None:
            raise NotFoundError("role_not_found", "Default role is not seeded")
        matched_groups = (
            list(
                await session.scalars(
                    select(Group).where(Group.name.in_(identity.groups))
                )
            )
            if sync_groups and identity.groups
            else []
        )
        user = User(
            email=identity.email.strip().lower(),
            password_hash=hash_password(secrets.token_urlsafe(32)),
            is_active=True,
            role=role,
            groups=matched_groups,
            auth_provider=provider,
            external_subject=identity.subject,
        )
        session.add(user)
        await session.commit()
        user = await users.get_active_user_with_access(session, user.id)
        assert user is not None
    else:
        if not user.is_active:
            raise NotAuthenticatedError("account_disabled", "Account is disabled")
        user.auth_provider = provider
        user.external_subject = identity.subject
        if sync_groups:
            matched_groups = (
                list(
                    await session.scalars(
                        select(Group).where(Group.name.in_(identity.groups))
                    )
                )
                if identity.groups
                else []
            )
            user.groups = matched_groups
        await session.commit()
        user = await users.get_active_user_with_access(session, user.id)
        assert user is not None

    await record_auth_event(
        session,
        event=f"login_{provider}",
        email=user.email,
        ip_address=ip,
        user_id=user.id,
    )
    return user, create_session(store, user.id)
