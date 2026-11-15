from alembic import command
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine

from conftest import alembic_config, run

SUITE_TABLES = {
    "invitations",
    "fit_users",
    "users",
    "groups",
    "user_groups",
    "roles",
    "permissions",
    "role_permissions",
    "jobs",
}


async def _tables(url: str) -> set[str]:
    engine = create_async_engine(url)
    async with engine.connect() as connection:
        names = await connection.run_sync(
            lambda sync: set(inspect(sync).get_table_names())
        )
    await engine.dispose()
    return names


def test_suite_migration_given_downgrade_then_upgrade_drops_and_restores_tables(
    suite_database_url: str,
) -> None:
    command.downgrade(alembic_config(), "base")
    assert not SUITE_TABLES & run(_tables(suite_database_url))
    command.upgrade(alembic_config(), "head")
    assert SUITE_TABLES <= run(_tables(suite_database_url))
