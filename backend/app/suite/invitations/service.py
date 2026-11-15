"""Suite invitations: SHA-256 token hashing, expiration, revocation, seat limit."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from flask import current_app, has_app_context
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.bloom import EmailBloomFilter
from app.core.errors import (
    ConflictError,
    DomainError,
    GoneError,
    NotFoundError,
    PermissionDeniedError,
)
from app.core.security import hash_password
from app.suite.invitations.models import Invitation
from app.suite.invitations.schemas import InvitationCreate
from app.suite.roles.catalogue import ADMIN_ROLE
from app.suite.users import service as users
from app.suite.users.models import User

_MAX_USERS_MESSAGE = "Limite utenti contrattuale raggiunto"


def hash_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest stored in DB instead of the plaintext token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


async def count_occupied_seats(
    session: AsyncSession, now: datetime | None = None
) -> int:
    """Active users plus non-expired pending invitations."""
    current = now or datetime.now(UTC)
    active_users = (
        await session.scalar(
            select(func.count()).select_from(User).where(User.is_active.is_(True))
        )
        or 0
    )
    pending_invites = (
        await session.scalar(
            select(func.count())
            .select_from(Invitation)
            .where(Invitation.status == "pending", Invitation.expires_at > current)
        )
        or 0
    )
    return active_users + pending_invites


async def ensure_seat_available(
    session: AsyncSession, max_users: int | None
) -> None:
    if max_users is None:
        return
    if await count_occupied_seats(session) >= max_users:
        raise PermissionDeniedError("max_users_reached", _MAX_USERS_MESSAGE)


async def list_invitations(session: AsyncSession) -> tuple[list[Invitation], int]:
    total = await session.scalar(select(func.count()).select_from(Invitation)) or 0
    rows = list(
        await session.scalars(
            select(Invitation)
            .order_by(Invitation.created_at.desc())
            .options(selectinload(Invitation.role))
        )
    )
    return rows, total


async def create_invitation(
    session: AsyncSession,
    data: InvitationCreate,
    *,
    invited_by_id: uuid.UUID | None,
    ttl_hours: int,
    max_users: int | None,
) -> tuple[Invitation, str]:
    await ensure_seat_available(session, max_users)
    if await users.get_user_by_email(session, data.email) is not None:
        raise ConflictError("email_taken", "A user with this email already exists")

    now = datetime.now(UTC)
    existing_pending = await session.scalar(
        select(Invitation).where(
            func.lower(Invitation.email) == data.email.lower(),
            Invitation.status == "pending",
            Invitation.expires_at > now,
        )
    )
    if existing_pending is not None:
        raise ConflictError(
            "invitation_already_pending",
            "An active invitation for this email already exists",
        )

    role = await users.resolve_role(session, data.role)
    if data.groups:
        await users.resolve_groups(session, data.groups)

    raw_token = secrets.token_urlsafe(32)
    invitation = Invitation(
        email=data.email,
        role=role,
        groups_json=sorted(data.groups),
        token_hash=hash_token(raw_token),
        status="pending",
        expires_at=now + timedelta(hours=ttl_hours),
        invited_by_id=invited_by_id,
    )
    session.add(invitation)
    await session.commit()
    loaded = await _require_invitation(session, invitation.id)
    return loaded, raw_token


async def create_first_admin_invitation(
    session: AsyncSession, email: str, ttl_hours: int = 72
) -> tuple[Invitation, str]:
    """Issue a one-time admin invitation for initial SaaS workspace onboarding."""
    data = InvitationCreate(email=email, role=ADMIN_ROLE, groups=[])
    return await create_invitation(
        session,
        data,
        invited_by_id=None,
        ttl_hours=ttl_hours,
        max_users=None,
    )


async def revoke_invitation(
    session: AsyncSession, invitation_id: uuid.UUID
) -> Invitation:
    invitation = await _require_invitation(session, invitation_id)
    if invitation.status != "pending":
        raise ConflictError(
            "invitation_not_pending", "Only pending invitations can be revoked"
        )
    invitation.status = "revoked"
    invitation.updated_at = func.now()
    await session.commit()
    return await _require_invitation(session, invitation_id)


async def verify_invitation(session: AsyncSession, raw_token: str) -> Invitation:
    if not raw_token:
        raise DomainError("invalid_invitation", "Invalid or unknown invitation token")
    invitation = await session.scalar(
        select(Invitation)
        .where(Invitation.token_hash == hash_token(raw_token))
        .options(selectinload(Invitation.role))
    )
    if invitation is None or invitation.status != "pending":
        raise DomainError("invalid_invitation", "Invalid or used invitation token")
    if invitation.expires_at <= datetime.now(UTC):
        raise GoneError("invitation_expired", "This invitation has expired")
    return invitation


async def accept_invitation(
    session: AsyncSession, raw_token: str, password: str
) -> User:
    invitation = await verify_invitation(session, raw_token)
    if await users.get_user_by_email(session, invitation.email) is not None:
        raise ConflictError("email_taken", "A user with this email already exists")

    groups = (
        await users.resolve_groups(session, invitation.groups_json)
        if invitation.groups_json
        else []
    )
    user = User(
        email=invitation.email,
        password_hash=hash_password(password),
        is_active=True,
        role=invitation.role,
        groups=groups,
    )
    invitation.status = "accepted"
    invitation.accepted_at = datetime.now(UTC)
    invitation.updated_at = func.now()
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as error:
        raise ConflictError(
            "email_taken", "A user with this email already exists"
        ) from error
    await session.refresh(user)
    if has_app_context():
        bloom = current_app.extensions.get("suite_email_bloom")
        if isinstance(bloom, EmailBloomFilter):
            bloom.add(user.email)
    return user


async def _require_invitation(
    session: AsyncSession, invitation_id: uuid.UUID
) -> Invitation:
    invitation = await session.scalar(
        select(Invitation)
        .where(Invitation.id == invitation_id)
        .options(selectinload(Invitation.role))
        .execution_options(populate_existing=True)
    )
    if invitation is None:
        raise NotFoundError("invitation_not_found", "Invitation not found")
    return invitation
