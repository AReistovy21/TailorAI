"""Suite API keys: creation, listing, revocation, and token authentication."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import NotFoundError
from app.suite.api_keys.models import ApiKey
from app.suite.api_keys.schemas import ApiKeyCreate, ApiKeyCreated, ApiKeyRead
from app.suite.roles.models import Role
from app.suite.users.models import User

KEY_PREFIX = "tai_"


def hash_api_key(raw_key: str) -> str:
    """Return the SHA-256 hex digest of a raw API key."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


async def list_api_keys(
    session: AsyncSession, user_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[ApiKeyRead], int]:
    """Return a page of the caller's API keys and total count."""
    total = (
        await session.scalar(
            select(func.count()).select_from(ApiKey).where(ApiKey.user_id == user_id)
        )
        or 0
    )
    rows = (
        await session.scalars(
            select(ApiKey)
            .where(ApiKey.user_id == user_id)
            .order_by(ApiKey.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()
    return [ApiKeyRead.model_validate(row) for row in rows], total


async def create_api_key(
    session: AsyncSession, user_id: uuid.UUID, data: ApiKeyCreate
) -> ApiKeyCreated:
    """Create a hashed API key for `user_id` and return the raw secret once."""
    raw_key = f"{KEY_PREFIX}{secrets.token_urlsafe(32)}"
    expires_at = (
        datetime.now(UTC) + timedelta(days=data.expires_in_days)
        if data.expires_in_days is not None
        else None
    )
    row = ApiKey(
        user_id=user_id,
        name=data.name,
        key_prefix=raw_key[:12],
        key_hash=hash_api_key(raw_key),
        expires_at=expires_at,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    base = ApiKeyRead.model_validate(row)
    return ApiKeyCreated(**base.model_dump(), raw_key=raw_key)


async def revoke_api_key(
    session: AsyncSession, user_id: uuid.UUID, key_id: uuid.UUID
) -> None:
    """Revoke an API key owned by `user_id`, or raise 404 if missing."""
    row = await session.scalar(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user_id)
    )
    if row is None:
        raise NotFoundError("api_key_not_found", "API key not found")
    if row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)
        await session.commit()


async def revoke_user_api_keys(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Revoke all active API keys belonging to `user_id` in the caller's transaction."""
    await session.execute(
        update(ApiKey)
        .where(ApiKey.user_id == user_id, ApiKey.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


async def authenticate_api_key(session: AsyncSession, raw_key: str) -> User | None:
    """Return the active owner of a valid, unrevoked, unexpired API key, or None."""
    if not raw_key.startswith(KEY_PREFIX):
        return None
    now = datetime.now(UTC)
    row = await session.scalar(
        select(ApiKey)
        .where(
            ApiKey.key_hash == hash_api_key(raw_key),
            ApiKey.revoked_at.is_(None),
            or_(ApiKey.expires_at.is_(None), ApiKey.expires_at > now),
        )
        .options(
            selectinload(ApiKey.user)
            .selectinload(User.role)
            .selectinload(Role.permissions),
            selectinload(ApiKey.user).selectinload(User.groups),
        )
    )
    if row is None or not row.user.is_active:
        return None
    row.last_used_at = now
    await session.commit()
    return row.user
