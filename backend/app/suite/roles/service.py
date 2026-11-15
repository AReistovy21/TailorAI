"""Roles and permissions: startup seeding and the role-management rules."""

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import ConflictError, NotFoundError
from app.suite.roles.catalogue import ADMIN_ROLE, PERMISSIONS, SYSTEM_ROLES
from app.suite.roles.models import Permission, Role
from app.suite.roles.schemas import RoleCreate, RoleUpdate
from app.suite.users.service import count_users_with_role


async def seed_system_roles(session: AsyncSession) -> None:
    """Create missing catalogue permissions and system roles; admin always gets all."""
    # shortcut: two processes seeding an empty DB at once can hit a unique violation;
    # seed from a single release step before running several workers.
    catalogue = {p.name: p for p in await session.scalars(select(Permission))}
    for name, description in PERMISSIONS.items():
        if name not in catalogue:
            catalogue[name] = Permission(name=name, description=description)
            session.add(catalogue[name])
    existing = {
        role.name: role
        for role in await session.scalars(
            select(Role)
            .where(Role.name.in_(SYSTEM_ROLES))
            .options(selectinload(Role.permissions))
        )
    }
    for name, permission_names in SYSTEM_ROLES.items():
        role = existing.get(name)
        if role is None:
            session.add(
                Role(
                    name=name,
                    is_system=True,
                    permissions=[catalogue[p] for p in permission_names],
                )
            )
        elif name == ADMIN_ROLE:
            role.permissions = list(catalogue.values())
    await session.commit()


async def list_permissions(
    session: AsyncSession, limit: int, offset: int
) -> tuple[Sequence[Permission], int]:
    """A page of the permission catalogue and its total size."""
    rows = await session.scalars(
        select(Permission).order_by(Permission.name).limit(limit).offset(offset)
    )
    total = await session.scalar(select(func.count()).select_from(Permission))
    return rows.all(), total or 0


async def list_roles(
    session: AsyncSession, limit: int, offset: int
) -> tuple[Sequence[Role], int]:
    """A page of roles, ordered by name, and the total count."""
    rows = await session.scalars(
        select(Role)
        .options(selectinload(Role.permissions))
        .order_by(Role.name)
        .limit(limit)
        .offset(offset)
    )
    total = await session.scalar(select(func.count()).select_from(Role))
    return rows.all(), total or 0


async def get_role(session: AsyncSession, role_id: uuid.UUID) -> Role | None:
    """The role with its permissions, or None."""
    return await session.scalar(
        select(Role)
        .where(Role.id == role_id)
        .options(selectinload(Role.permissions))
        .execution_options(populate_existing=True)
    )


async def create_role(session: AsyncSession, data: RoleCreate) -> Role:
    """Create a custom role with the chosen catalogue permissions."""
    await _ensure_name_free(session, data.name)
    role = Role(
        name=data.name,
        description=data.description,
        is_system=False,
        permissions=list(await _resolve_permissions(session, data.permissions)),
    )
    session.add(role)
    await _commit(session)
    return await _require_role(session, role.id)


async def update_role(
    session: AsyncSession, role_id: uuid.UUID, data: RoleUpdate
) -> Role:
    """Apply the sent fields; sent permissions replace the whole set."""
    role = await _require_role(session, role_id)
    if data.name is not None and data.name != role.name:
        _ensure_not_protected(role)
        await _ensure_name_free(session, data.name)
        role.name = data.name
    if "description" in data.model_fields_set:
        role.description = data.description
    if data.permissions is not None:
        permissions = await _resolve_permissions(session, data.permissions)
        lost = {p.id for p in role.permissions} - {p.id for p in permissions}
        if role.name == ADMIN_ROLE and lost:
            raise ConflictError(
                "admin_role_protected", "The admin role cannot lose permissions"
            )
        role.permissions = list(permissions)
    role.updated_at = func.now()  # DB clock, same source as created_at
    await _commit(session)
    return await _require_role(session, role_id)


async def delete_role(session: AsyncSession, role_id: uuid.UUID) -> None:
    """Delete a custom role that no user holds."""
    role = await _require_role(session, role_id)
    _ensure_not_protected(role)
    if await count_users_with_role(session, role_id):
        raise ConflictError("role_in_use", "The role is assigned to at least one user")
    await session.execute(delete(Role).where(Role.id == role_id))
    await session.commit()


async def _require_role(session: AsyncSession, role_id: uuid.UUID) -> Role:
    role = await get_role(session, role_id)
    if role is None:
        raise NotFoundError("role_not_found", "Role not found")
    return role


def _ensure_not_protected(role: Role) -> None:
    if role.name == ADMIN_ROLE:
        raise ConflictError(
            "admin_role_protected", "The admin role cannot be renamed or deleted"
        )
    if role.is_system:
        raise ConflictError(
            "system_role_protected", "System roles cannot be renamed or deleted"
        )


async def _ensure_name_free(session: AsyncSession, name: str) -> None:
    if await session.scalar(select(Role.id).where(Role.name == name)):
        raise ConflictError("role_name_taken", f"A role named {name} already exists")


async def _resolve_permissions(
    session: AsyncSession, names: Sequence[str]
) -> Sequence[Permission]:
    rows = (
        await session.scalars(select(Permission).where(Permission.name.in_(names)))
    ).all()
    unknown = sorted(set(names) - {p.name for p in rows})
    if unknown:
        raise ConflictError(
            "unknown_permission", f"Unknown permissions: {', '.join(unknown)}"
        )
    return rows


async def _commit(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as error:
        # The role name is the only unique value written here: a concurrent create won.
        raise ConflictError(
            "role_name_taken", "A role with this name already exists"
        ) from error
