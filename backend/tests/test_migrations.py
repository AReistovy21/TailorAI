from alembic import command
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine

from conftest import alembic_config, run

CORE_TABLES = {"users", "jobs"}
REMOVED_TABLES = {
    "fit_users",
    "groups",
    "user_groups",
    "roles",
    "permissions",
    "role_permissions",
}


async def _tables(url: str) -> set[str]:
    engine = create_async_engine(url)
    async with engine.connect() as connection:
        names = await connection.run_sync(
            lambda sync: set(inspect(sync).get_table_names())
        )
    await engine.dispose()
    return names


def test_core_migration_given_downgrade_then_upgrade_drops_and_restores_tables(
    core_database_url: str,
) -> None:
    command.downgrade(alembic_config(), "base")
    assert not CORE_TABLES & run(_tables(core_database_url))
    command.upgrade(alembic_config(), "head")
    assert CORE_TABLES <= run(_tables(core_database_url))


def test_core_migration_given_head_has_no_suite_tables(core_database_url: str) -> None:
    assert not REMOVED_TABLES & run(_tables(core_database_url))
