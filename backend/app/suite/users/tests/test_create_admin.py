"""`flask create-admin` CLI command (TAILOR-46)."""

from flask import Flask
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.security import verify_password
from app.suite.users.models import User
from conftest import run, sessionmaker_of

EMAIL = "admin@quantlab.io"
PASSWORD = "Password123!"


def _invoke(app: Flask, *args: str) -> tuple[int, str]:
    result = app.test_cli_runner().invoke(args=["create-admin", *args])
    return result.exit_code, result.output


def _users(app: Flask) -> list[User]:
    async def _load() -> list[User]:
        async with sessionmaker_of(app)() as session:
            rows = await session.scalars(select(User).options(selectinload(User.role)))
            return list(rows)

    return run(_load())


def test_create_admin_given_empty_db_stores_admin_with_hashed_password(
    app: Flask,
) -> None:
    exit_code, output = _invoke(app, "--email", EMAIL, "--password", PASSWORD)

    assert exit_code == 0, output
    assert EMAIL in output
    assert PASSWORD not in output
    [user] = _users(app)
    assert user.email == EMAIL
    assert user.role.name == "admin"
    assert user.is_active is True
    assert user.password_hash != PASSWORD
    assert user.password_hash.startswith("$argon2id$")
    assert verify_password(PASSWORD, user.password_hash)


def test_create_admin_given_mixed_case_email_stores_it_lowercase(app: Flask) -> None:
    exit_code, _ = _invoke(app, "--email", "Admin@QuantLab.io", "--password", PASSWORD)
    assert exit_code == 0
    assert _users(app)[0].email == EMAIL


def test_create_admin_given_existing_email_fails_clearly(app: Flask) -> None:
    _invoke(app, "--email", EMAIL, "--password", PASSWORD)

    exit_code, output = _invoke(
        app, "--email", EMAIL.upper(), "--password", "Another123!"
    )

    assert exit_code != 0
    assert "already exists" in output
    assert len(_users(app)) == 1


def test_create_admin_given_invalid_email_fails_without_storing(app: Flask) -> None:
    exit_code, output = _invoke(app, "--email", "not-an-email", "--password", PASSWORD)
    assert exit_code != 0
    assert "email" in output
    assert _users(app) == []


def test_create_admin_given_short_password_fails_without_storing(app: Flask) -> None:
    exit_code, output = _invoke(app, "--email", EMAIL, "--password", "short")
    assert exit_code != 0
    assert "password" in output
    assert _users(app) == []


def test_create_admin_given_missing_option_fails(app: Flask) -> None:
    exit_code, _ = _invoke(app, "--email", EMAIL)
    assert exit_code != 0
    assert _users(app) == []
