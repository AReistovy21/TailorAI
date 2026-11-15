"""Suite user queries used by other Suite features."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.suite.roles.models import Role
from app.suite.users.models import User


async def get_active_user_with_access(
    session: AsyncSession, user_id: uuid.UUID
) -> User | None:
    """The active user with role permissions and groups loaded, or None."""
    return await session.scalar(
        select(User)
        .where(User.id == user_id, User.is_active.is_(True))
        .options(
            selectinload(User.role).selectinload(Role.permissions),
            selectinload(User.groups),
        )
    )


async def count_users_with_role(session: AsyncSession, role_id: uuid.UUID) -> int:
    """How many users (active or not) hold the role."""
    count = await session.scalar(select(func.count()).where(User.role_id == role_id))
    return count or 0
