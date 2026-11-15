from datetime import UTC, datetime, timedelta

from flask import Flask
from flask.testing import FlaskClient

from app.suite.privacy.models import AuthLog
from conftest import LoginFactory, create_user, run, sessionmaker_of

PRIVACY = "/api/suite/privacy"


def test_auth_logs_given_no_permission_returns_403(
    client: FlaskClient, login: LoginFactory
) -> None:
    login(role_name="software_engineer")
    assert client.get(f"{PRIVACY}/auth-logs").status_code == 403


def test_login_records_auth_log_and_purge_deletes_expired_only(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    create_user(app, "audit@quantlab.io", "correct-password-123", role_name="admin")
    csrf = client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    login_resp = client.post(
        "/api/suite/auth/login",
        json={"email": "audit@quantlab.io", "password": "correct-password-123"},
        headers={"X-CSRF-Token": csrf},
    )
    assert login_resp.status_code == 200

    # Insert an expired log row (120 days old)
    async def _seed_old_log() -> None:
        async with sessionmaker_of(app)() as session:
            session.add(
                AuthLog(
                    email="old@quantlab.io",
                    event="login_failed",
                    ip_address="127.0.0.1",
                    created_at=datetime.now(UTC) - timedelta(days=120),
                )
            )
            await session.commit()

    run(_seed_old_log())

    logs_resp = client.get(f"{PRIVACY}/auth-logs")
    assert logs_resp.status_code == 200
    assert logs_resp.get_json()["total"] == 2

    authed_csrf = client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    purge_resp = client.post(
        f"{PRIVACY}/auth-logs/purge",
        json={"retentionDays": 90},
        headers={"X-CSRF-Token": authed_csrf},
    )
    assert purge_resp.status_code == 200
    assert purge_resp.get_json()["deletedCount"] == 1

    after_resp = client.get(f"{PRIVACY}/auth-logs")
    assert after_resp.get_json()["total"] == 1


def test_export_and_delete_my_account_gdpr(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    # Ensure another admin exists so deleting a non-last user is allowed
    login(role_name="admin")
    user = login(role_name="software_engineer")

    export_resp = client.get(f"{PRIVACY}/me/export")
    assert export_resp.status_code == 200
    exported = export_resp.get_json()
    assert exported["account"]["id"] == str(user.user_id)
    assert "apiKeys" in exported
    assert "authLogs" in exported

    del_resp = client.delete(f"{PRIVACY}/me", headers=user.headers)
    assert del_resp.status_code == 204
    assert client.get("/api/suite/auth/me").status_code == 401


def test_delete_my_account_given_last_admin_returns_409(
    client: FlaskClient, login: LoginFactory
) -> None:
    admin = login(role_name="admin")
    resp = client.delete(f"{PRIVACY}/me", headers=admin.headers)
    assert resp.status_code == 409
    assert resp.get_json()["detail"]["code"] == "last_admin_protected"
