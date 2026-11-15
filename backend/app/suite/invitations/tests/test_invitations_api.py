"""Tests for Suite invitations, SHA-256 token hashing, expiration, revocation,
MAX_USERS seat limit, and first-admin onboarding CLI.
"""

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select

from app.core.settings import Settings
from app.main import create_app
from app.suite.invitations.models import Invitation
from app.suite.invitations.service import hash_token
from conftest import (
    ALLOWED_ORIGIN,
    FakeSessionStore,
    LoginFactory,
    run,
    sessionmaker_of,
)

INVITE_URL = "/api/suite/users/invite"
LIST_URL = "/api/suite/invitations"
VERIFY_URL = "/api/suite/invitations/verify"
ACCEPT_URL = "/api/suite/invitations/accept"


def _csrf(client: FlaskClient) -> str:
    token: str = client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    return token


def _extract_token(invite_url: str) -> str:
    return parse_qs(urlparse(invite_url).query)["token"][0]


def test_invite_accept_and_login_flow(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    admin = login(role_name="admin")

    res = client.post(
        INVITE_URL,
        json={"email": "collega@quantlab.io", "role": "software_engineer"},
        headers={"X-CSRF-Token": admin.csrf},
    )
    assert res.status_code == 201
    body = res.get_json()
    assert body["status"] == "pending"
    assert body["emailSent"] is False
    raw_token = _extract_token(body["inviteUrl"])

    async def _stored_hash() -> str:
        async with sessionmaker_of(app)() as session:
            row = await session.scalar(select(Invitation))
            assert row is not None
            token_hash: str = row.token_hash
            return token_hash

    stored = run(_stored_hash())
    assert stored == hash_token(raw_token)
    assert raw_token not in stored

    # Public verify & accept by the invited colleague
    guest = app.test_client()
    verify = guest.get(f"{VERIFY_URL}?token={raw_token}")
    assert verify.status_code == 200
    assert verify.get_json()["email"] == "collega@quantlab.io"

    accept = guest.post(
        ACCEPT_URL,
        json={"token": raw_token, "password": "strong-password-1"},
        headers={"X-CSRF-Token": _csrf(guest)},
    )
    assert accept.status_code == 200

    # Can now sign in
    login_res = guest.post(
        "/api/suite/auth/login",
        json={"email": "collega@quantlab.io", "password": "strong-password-1"},
        headers={"X-CSRF-Token": _csrf(guest)},
    )
    assert login_res.status_code == 200

    # Reusing consumed token fails with 400
    reuse = guest.post(
        ACCEPT_URL,
        json={"token": raw_token, "password": "another-password-1"},
        headers={"X-CSRF-Token": _csrf(guest)},
    )
    assert reuse.status_code == 400
    assert reuse.get_json()["detail"]["code"] == "invalid_invitation"


def test_invite_given_non_admin_returns_403(
    client: FlaskClient, login: LoginFactory
) -> None:
    other = login(role_name="stakeholder")
    res = client.post(
        INVITE_URL,
        json={"email": "x@quantlab.io", "role": "software_engineer"},
        headers={"X-CSRF-Token": other.csrf},
    )
    assert res.status_code == 403
    assert client.get(LIST_URL).status_code == 403


def test_expired_invitation_returns_410_gone(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    admin = login(role_name="admin")
    res = client.post(
        INVITE_URL,
        json={"email": "late@quantlab.io", "role": "software_engineer"},
        headers={"X-CSRF-Token": admin.csrf},
    )
    raw_token = _extract_token(res.get_json()["inviteUrl"])

    async def _expire() -> None:
        async with sessionmaker_of(app)() as session:
            row = await session.scalar(select(Invitation))
            assert row is not None
            row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
            await session.commit()

    run(_expire())

    guest = app.test_client()
    assert guest.get(f"{VERIFY_URL}?token={raw_token}").status_code == 410
    accept = guest.post(
        ACCEPT_URL,
        json={"token": raw_token, "password": "strong-password-1"},
        headers={"X-CSRF-Token": _csrf(guest)},
    )
    assert accept.status_code == 410
    assert accept.get_json()["detail"]["code"] == "invitation_expired"


def test_revoke_invitation_invalidates_token(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    admin = login(role_name="admin")
    res = client.post(
        INVITE_URL,
        json={"email": "revoked@quantlab.io", "role": "software_engineer"},
        headers={"X-CSRF-Token": admin.csrf},
    )
    inv_id = res.get_json()["id"]
    raw_token = _extract_token(res.get_json()["inviteUrl"])

    rev = client.post(
        f"/api/suite/invitations/{inv_id}/revoke",
        headers={"X-CSRF-Token": admin.csrf},
    )
    assert rev.status_code == 200
    assert rev.get_json()["status"] == "revoked"

    guest = app.test_client()
    accept = guest.post(
        ACCEPT_URL,
        json={"token": raw_token, "password": "strong-password-1"},
        headers={"X-CSRF-Token": _csrf(guest)},
    )
    assert accept.status_code == 400


def test_max_users_limit_blocks_invite_until_revoked(
    app: Flask, suite_database_url: str, session_store: FakeSessionStore
) -> None:
    app.extensions["suite_settings"] = Settings(
        suite_database_url=suite_database_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
        max_users=2,
    )
    # Create 1 active admin via login helper pattern
    from conftest import create_user

    create_user(app, "admin@quantlab.io", "Password123!", role_name="admin")
    c = app.test_client()
    csrf = _csrf(c)
    c.post(
        "/api/suite/auth/login",
        json={"email": "admin@quantlab.io", "password": "Password123!"},
        headers={"X-CSRF-Token": csrf},
    )
    csrf = _csrf(c)

    first = c.post(
        INVITE_URL,
        json={"email": "seat2@quantlab.io", "role": "software_engineer"},
        headers={"X-CSRF-Token": csrf},
    )
    assert first.status_code == 201
    first_id = first.get_json()["id"]

    blocked = c.post(
        INVITE_URL,
        json={"email": "seat3@quantlab.io", "role": "software_engineer"},
        headers={"X-CSRF-Token": csrf},
    )
    assert blocked.status_code == 403
    assert blocked.get_json()["detail"]["code"] == "max_users_reached"
    assert (
        "Limite utenti contrattuale raggiunto"
        in blocked.get_json()["detail"]["message"]
    )

    # Revoking the pending invite frees the seat again
    assert (
        c.post(
            f"/api/suite/invitations/{first_id}/revoke",
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 200
    )
    retry = c.post(
        INVITE_URL,
        json={"email": "seat3@quantlab.io", "role": "software_engineer"},
        headers={"X-CSRF-Token": csrf},
    )
    assert retry.status_code == 201


def test_invite_admin_cli_issues_one_time_admin_invite(
    suite_database_url: str, session_store: FakeSessionStore, app: Flask
) -> None:
    cli_app = create_app(
        Settings(
            suite_database_url=suite_database_url,
            redis_url="redis://unused",
            allowed_origin=ALLOWED_ORIGIN,
        ),
        session_store=session_store,
    )
    result = cli_app.test_cli_runner().invoke(
        args=["invite-admin", "--email", "boss@quantlab.io"]
    )
    assert result.exit_code == 0
    url = result.output.strip().split("Admin invite URL: ")[1]
    token = _extract_token(url)

    guest = cli_app.test_client()
    accept = guest.post(
        ACCEPT_URL,
        json={"token": token, "password": "admin-password-1"},
        headers={"X-CSRF-Token": _csrf(guest)},
    )
    assert accept.status_code == 200

    # Reuse blocked
    assert (
        guest.post(
            ACCEPT_URL,
            json={"token": token, "password": "admin-password-2"},
            headers={"X-CSRF-Token": _csrf(guest)},
        ).status_code
        == 400
    )
