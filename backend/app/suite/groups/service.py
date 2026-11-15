"""Suite groups: startup seeding, CRUD for custom groups, and member management."""

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import ConflictError, NotFoundError
from app.suite.groups.catalogue import SYSTEM_GROUPS
from app.suite.groups.schemas import (
    GroupCreate,
    GroupDetailRead,
    GroupMemberRead,
    GroupRead,
    GroupUpdate,
)
from app.suite.users.models import Group, User, user_groups


async def seed_system_groups(session: AsyncSession) -> None:
    """Create missing system groups at startup without overwriting edits."""
    existing = {
        group.name: group
        for group in await session.scalars(
            select(Group).where(Group.name.in_(SYSTEM_GROUPS))
        )
    }
    for name, description in SYSTEM_GROUPS.items():
        group = existing.get(name)
        if group is None:
            session.add(Group(name=name, description=description, is_system=True))
        elif not group.is_system:
            group.is_system = True
    await session.commit()


async def list_groups(
    session: AsyncSession, limit: int, offset: int
) -> tuple[list[GroupRead], int]:
    """Return a page of groups ordered by name with member counts and total count."""
    count_subq = (
        select(
            user_groups.c.group_id,
            func.count(user_groups.c.user_id).label("member_count"),
        )
        .group_by(user_groups.c.group_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(
                Group,
                func.coalesce(count_subq.c.member_count, 0).label("member_count"),
            )
            .outerjoin(count_subq, Group.id == count_subq.c.group_id)
            .order_by(Group.is_system.desc(), Group.name.asc())
            .limit(limit)
            .offset(offset)
        )
    ).all()
    total = await session.scalar(select(func.count()).select_from(Group)) or 0
    items = [_to_group_read(group, int(count)) for group, count in rows]
    return items, total


async def get_group(session: AsyncSession, group_id: uuid.UUID) -> Group | None:
    """Return a group with its members and their roles loaded, or None."""
    return await session.scalar(
        select(Group)
        .where(Group.id == group_id)
        .options(selectinload(Group.users).selectinload(User.role))
        .execution_options(populate_existing=True)
    )


def to_group_detail_read(group: Group) -> GroupDetailRead:
    """Serialize a loaded Group ORM instance into GroupDetailRead."""
    members = [GroupMemberRead.model_validate(user) for user in group.users]
    return GroupDetailRead(
        id=group.id,
        name=group.name,
        description=group.description,
        is_system=group.is_system,
        member_count=len(members),
        created_at=group.created_at,
        updated_at=group.updated_at,
        members=members,
    )


async def create_group(session: AsyncSession, data: GroupCreate) -> GroupDetailRead:
    """Create a custom group."""
    await _ensure_name_free(session, data.name)
    group = Group(name=data.name, description=data.description, is_system=False)
    session.add(group)
    await _commit(session)
    return to_group_detail_read(await _require_group(session, group.id))


async def update_group(
    session: AsyncSession, group_id: uuid.UUID, data: GroupUpdate
) -> GroupDetailRead:
    """Apply the sent fields; system groups cannot be renamed."""
    group = await _require_group(session, group_id)
    if data.name is not None and data.name != group.name:
        _ensure_not_protected(group)
        await _ensure_name_free(session, data.name)
        group.name = data.name
    if "description" in data.model_fields_set:
        group.description = data.description
    group.updated_at = func.now()
    await _commit(session)
    return to_group_detail_read(await _require_group(session, group_id))


async def delete_group(session: AsyncSession, group_id: uuid.UUID) -> None:
    """Delete a custom group that has no members."""
    group = await _require_group(session, group_id)
    _ensure_not_protected(group)
    if group.users:
        raise ConflictError(
            "group_in_use", "The group is assigned to at least one user"
        )
    await session.execute(delete(Group).where(Group.id == group_id))
    await session.commit()


async def add_group_member(
    session: AsyncSession, group_id: uuid.UUID, user_id: uuid.UUID
) -> GroupDetailRead:
    """Add an existing user to the group (idempotent if already a member)."""
    group = await _require_group(session, group_id)
    user = await session.scalar(
        select(User).where(User.id == user_id).options(selectinload(User.role))
    )
    if user is None:
        raise NotFoundError("user_not_found", "User not found")
    if all(member.id != user.id for member in group.users):
        group.users.append(user)
        await session.commit()
    return to_group_detail_read(await _require_group(session, group_id))


async def remove_group_member(
    session: AsyncSession, group_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    """Remove a user from the group."""
    group = await _require_group(session, group_id)
    user = next((member for member in group.users if member.id == user_id), None)
    if user is None:
        raise NotFoundError("member_not_found", "User is not a member of this group")
    group.users.remove(user)
    await session.commit()


def _to_group_read(group: Group, member_count: int) -> GroupRead:
    return GroupRead(
        id=group.id,
        name=group.name,
        description=group.description,
        is_system=group.is_system,
        member_count=member_count,
        created_at=group.created_at,
        updated_at=group.updated_at,
    )


async def _require_group(session: AsyncSession, group_id: uuid.UUID) -> Group:
    group = await get_group(session, group_id)
    if group is None:
        raise NotFoundError("group_not_found", "Group not found")
    return group


def _ensure_not_protected(group: Group) -> None:
    if group.is_system:
        raise ConflictError(
            "system_group_protected", "System groups cannot be renamed or deleted"
        )


async def _ensure_name_free(session: AsyncSession, name: str) -> None:
    if await session.scalar(select(Group.id).where(Group.name == name)):
        raise ConflictError("group_name_taken", f"A group named {name} already exists")


async def _commit(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as error:
        raise ConflictError(
            "group_name_taken", "A group with this name already exists"
        ) from error
