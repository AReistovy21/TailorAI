"""CLI command to purge expired authentication logs."""

import asyncio

import click
from flask import current_app
from flask.cli import with_appcontext

from app.suite.privacy.service import DEFAULT_RETENTION_DAYS, purge_expired_auth_logs


@click.command("purge-auth-logs")
@click.option(
    "--days",
    default=DEFAULT_RETENTION_DAYS,
    show_default=True,
    type=click.IntRange(min=1, max=3650),
    help="Delete authentication logs older than this many days.",
)
@with_appcontext
def purge_auth_logs_command(days: int) -> None:
    """Remove expired authentication logs according to the retention policy."""
    sessionmaker = current_app.extensions["suite_sessionmaker"]

    async def _run() -> int:
        async with sessionmaker() as session:
            return await purge_expired_auth_logs(session, retention_days=days)

    deleted = asyncio.run(_run())
    click.echo(f"Purged {deleted} authentication log(s) older than {days} days.")
