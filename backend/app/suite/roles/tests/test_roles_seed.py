from flask import Flask
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.suite.roles.catalogue import ADMIN_ROLE, PERMISSIONS, SYSTEM_ROLES
from app.suite.roles.models import Permission, Role
from app.suite.roles.service import seed_system_roles
from conftest import run, sessionmaker_of


async def _roles(app: Flask) -> dict[str, set[str]]:
    async with sessionmaker_of(app)() as session:
        roles = await session.scalars(
            select(Role).options(selectinload(Role.permissions))
        )
        return {role.name: {p.name for p in role.permissions} for role in roles}


def test_startup_given_empty_database_creates_system_roles_with_permissions(
    app: Flask,
) -> None:
    roles = run(_roles(app))
    assert set(SYSTEM_ROLES) == {
        "admin",
        "software_engineer",
        "fdaie",
        "stakeholder",
        "sistemista",
    }
    for name, permissions in SYSTEM_ROLES.items():
        assert roles[name] == set(permissions)


def test_startup_given_seed_admin_has_every_permission(app: Flask) -> None:
    assert run(_roles(app))[ADMIN_ROLE] == set(PERMISSIONS)
    assert {"users:manage", "roles:manage"} <= set(PERMISSIONS)


def test_startup_given_seed_only_admin_has_roles_manage(app: Flask) -> None:
    holders = {
        name for name, perms in run(_roles(app)).items() if "roles:manage" in perms
    }
    assert holders == {ADMIN_ROLE}


def test_seed_system_roles_given_second_run_creates_no_duplicates(app: Flask) -> None:
    async def _seed_twice_and_count() -> tuple[int, int]:
        async with sessionmaker_of(app)() as session:
            await seed_system_roles(session)
            await seed_system_roles(session)
            roles = await session.scalar(select(func.count()).select_from(Role))
            permissions = await session.scalar(
                select(func.count()).select_from(Permission)
            )
            return roles or 0, permissions or 0

    assert run(_seed_twice_and_count()) == (len(SYSTEM_ROLES), len(PERMISSIONS))


def test_seed_system_roles_given_edited_system_role_keeps_edit(app: Flask) -> None:
    async def _edit_and_reseed() -> set[str]:
        async with sessionmaker_of(app)() as session:
            role = (
                await session.scalars(
                    select(Role)
                    .where(Role.name == "stakeholder")
                    .options(selectinload(Role.permissions))
                )
            ).one()
            role.permissions = []
            await session.commit()
            await seed_system_roles(session)
        return (await _roles(app))["stakeholder"]

    assert run(_edit_and_reseed()) == set()


def test_seed_system_roles_given_admin_lost_permission_restores_it(app: Flask) -> None:
    async def _strip_and_reseed() -> set[str]:
        async with sessionmaker_of(app)() as session:
            admin = (
                await session.scalars(
                    select(Role)
                    .where(Role.name == ADMIN_ROLE)
                    .options(selectinload(Role.permissions))
                )
            ).one()
            admin.permissions = []
            await session.commit()
            await seed_system_roles(session)
        return (await _roles(app))[ADMIN_ROLE]

    assert run(_strip_and_reseed()) == set(PERMISSIONS)
