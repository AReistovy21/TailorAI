"""Suite users: queries for other Suite features, first admin and user updates."""

import uuid

from flask import current_app, has_app_context
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.bloom import EmailBloomFilter
from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.core.security import hash_password
from app.core.sessions import SessionStore, revoke_user_sessions
from app.suite.api_keys.service import revoke_user_api_keys
from app.suite.roles.catalogue import ADMIN_ROLE
from app.suite.roles.models import Role
from app.suite.users.models import Group, User
from app.suite.users.schemas import AdminCreate, UserCreate, UserUpdate

_WITH_ACCESS = (
    selectinload(User.role).selectinload(Role.permissions),
    selectinload(User.groups),
)
_EMAIL_TAKEN = ("email_taken", "A user with this email already exists")


async def get_active_user_with_access(
    session: AsyncSession, user_id: uuid.UUID
) -> User | None:
    """The active user with role permissions and groups loaded, or None."""
    return await session.scalar(
        select(User)
        .where(User.id == user_id, User.is_active.is_(True))
        .options(*_WITH_ACCESS)
    )


async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    """The user (active or not) with this email, any case, with access loaded."""
    return await session.scalar(
        select(User)
        .where(func.lower(User.email) == email.lower())
        .options(*_WITH_ACCESS)
    )


async def count_users_with_role(session: AsyncSession, role_id: uuid.UUID) -> int:
    """How many users (active or not) hold the role."""
    count = await session.scalar(select(func.count()).where(User.role_id == role_id))
    return count or 0


async def list_users(
    session: AsyncSession, limit: int, offset: int
) -> tuple[list[User], int]:
    """Return a page of Suite users ordered by creation time and total count."""
    total = await session.scalar(select(func.count()).select_from(User)) or 0
    rows = list(
        await session.scalars(
            select(User)
            .order_by(User.created_at.desc(), User.email.asc())
            .limit(limit)
            .offset(offset)
            .options(*_WITH_ACCESS)
        )
    )
    return rows, total


async def create_user(session: AsyncSession, data: UserCreate) -> User:
    """Create a Suite user with the given role and groups."""
    if await get_user_by_email(session, data.email) is not None:
        raise ConflictError(*_EMAIL_TAKEN)
    role = await resolve_role(session, data.role)
    groups = await resolve_groups(session, data.groups) if data.groups else []
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        is_active=data.is_active,
        role=role,
        groups=groups,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as error:
        raise ConflictError(*_EMAIL_TAKEN) from error
    if has_app_context():
        bloom = current_app.extensions.get("suite_email_bloom")
        if isinstance(bloom, EmailBloomFilter):
            bloom.add(user.email)
    return await _require_user(session, user.id)


async def create_admin(session: AsyncSession, data: AdminCreate) -> User:
    """Store an active user with the admin role and an Argon2id password hash."""
    if await get_user_by_email(session, data.email) is not None:
        raise ConflictError(*_EMAIL_TAKEN)
    role = await session.scalar(select(Role).where(Role.name == ADMIN_ROLE))
    if role is None:
        raise NotFoundError("role_not_found", "The admin role is not seeded")
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        is_active=True,
        role=role,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as error:
        # email is the only unique value written here: a concurrent create won.
        raise ConflictError(*_EMAIL_TAKEN) from error
    return user


async def update_user(
    session: AsyncSession,
    store: SessionStore,
    actor_id: uuid.UUID,
    user_id: uuid.UUID,
    data: UserUpdate,
) -> User:
    """Apply the sent fields; deactivation revokes every session of the user."""
    user = await _require_user(session, user_id)
    if user_id == actor_id and {"role", "groups"} & data.model_fields_set:
        raise PermissionDeniedError(
            "cannot_modify_self", "You cannot change your own role or groups"
        )
    if data.role is not None:
        user.role = await resolve_role(session, data.role)
    if data.groups is not None:
        user.groups = await resolve_groups(session, data.groups)
    if data.is_active is not None:
        user.is_active = data.is_active
    if data.is_active is False:
        await revoke_user_api_keys(session, user_id)
    user.updated_at = func.now()  # DB clock, same source as created_at
    await session.commit()
    if data.is_active is False:
        revoke_user_sessions(store, user_id)
    return await _require_user(session, user_id)


async def _require_user(session: AsyncSession, user_id: uuid.UUID) -> User:
    user = await session.scalar(
        select(User)
        .where(User.id == user_id)
        .options(*_WITH_ACCESS)
        .execution_options(populate_existing=True)
    )
    if user is None:
        raise NotFoundError("user_not_found", "User not found")
    return user


async def resolve_role(session: AsyncSession, name: str) -> Role:
    role = await session.scalar(select(Role).where(Role.name == name))
    if role is None:
        raise ConflictError("unknown_role", f"Unknown role: {name}")
    return role


async def resolve_groups(session: AsyncSession, names: list[str]) -> list[Group]:
    rows = list(await session.scalars(select(Group).where(Group.name.in_(names))))
    unknown = sorted(set(names) - {group.name for group in rows})
    if unknown:
        raise ConflictError("unknown_group", f"Unknown groups: {', '.join(unknown)}")
    return rows
