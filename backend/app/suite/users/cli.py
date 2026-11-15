"""`flask create-admin`: the operator creates the first Suite admin."""

import asyncio

import click
from flask.cli import with_appcontext
from pydantic import ValidationError

from app.core.errors import DomainError
from app.db.suite import get_suite_session
from app.suite.users import service
from app.suite.users.schemas import AdminCreate


@click.command("create-admin")
@click.option("--email", required=True, help="Email of the admin")
@click.option("--password", required=True, help="Password of the admin")
@with_appcontext
def create_admin_command(email: str, password: str) -> None:
    """Create a Suite user with the admin role."""
    try:
        data = AdminCreate.model_validate({"email": email, "password": password})
    except ValidationError as error:
        fields = ", ".join(str(item["loc"][0]) for item in error.errors())
        raise click.UsageError(f"Invalid {fields}") from error
    try:
        asyncio.run(_create(data))
    except DomainError as error:
        raise click.ClickException(error.message) from error
    click.echo(f"Admin {data.email} created")


async def _create(data: AdminCreate) -> None:
    async with get_suite_session() as session:
        await service.create_admin(session, data)
