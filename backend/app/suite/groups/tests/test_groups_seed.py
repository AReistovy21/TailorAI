from flask import Flask
from sqlalchemy import func, select

from app.suite.groups.catalogue import SYSTEM_GROUPS
from app.suite.groups.service import seed_system_groups
from app.suite.users.models import Group
from conftest import run, sessionmaker_of


def test_startup_given_empty_database_creates_system_groups(app: Flask) -> None:
    async def _groups() -> dict[str, tuple[bool, str | None]]:
        async with sessionmaker_of(app)() as session:
            rows = await session.scalars(select(Group))
            return {g.name: (g.is_system, g.description) for g in rows}

    groups = run(_groups())
    assert set(groups) == set(SYSTEM_GROUPS)
    for name, description in SYSTEM_GROUPS.items():
        assert groups[name] == (True, description)


def test_seed_system_groups_given_second_run_creates_no_duplicates(
    app: Flask,
) -> None:
    async def _seed_twice_and_count() -> int:
        async with sessionmaker_of(app)() as session:
            await seed_system_groups(session)
            await seed_system_groups(session)
            return await session.scalar(select(func.count()).select_from(Group)) or 0

    assert run(_seed_twice_and_count()) == len(SYSTEM_GROUPS)
