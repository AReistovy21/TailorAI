"""`flask invite-admin`: issue the initial admin invitation for a SaaS workspace."""

import asyncio

import click
from flask import current_app
from flask.cli import with_appcontext
from pydantic import TypeAdapter, ValidationError

from app.core.errors import DomainError
from app.core.schemas import Email
from app.core.settings import Settings
from app.db.suite import get_suite_session
from app.suite.invitations import service

_EMAIL = TypeAdapter(Email)


@click.command("invite-admin")
@click.option("--email", required=True, help="Email of the initial admin")
@with_appcontext
def invite_admin_command(email: str) -> None:
    """Create a one-time invitation with the admin role and print its onboarding URL."""
    try:
        normalized = _EMAIL.validate_python(email)
    except ValidationError as error:
        raise click.UsageError("Invalid email") from error
    settings: Settings = current_app.extensions["suite_settings"]
    try:
        raw_token = asyncio.run(_create(normalized, settings.invite_ttl_hours))
    except DomainError as error:
        raise click.ClickException(error.message) from error
    url = f"{settings.allowed_origin.rstrip('/')}/invite?token={raw_token}"
    click.echo(f"Admin invite URL: {url}")


async def _create(email: str, ttl_hours: int) -> str:
    async with get_suite_session() as session:
        _, raw_token = await service.create_first_admin_invitation(
            session, email, ttl_hours=ttl_hours
        )
        return raw_token
