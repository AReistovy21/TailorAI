from flask import Flask
from flask.testing import FlaskClient

from app.core.settings import Settings
from app.core.totp import generate_totp_code
from app.suite.security.service import ExternalIdentity
from conftest import LoginFactory, create_user


class _FakeGitHubClient:
    def exchange_code(self, code: str) -> ExternalIdentity | None:
        if code == "valid-gh-code":
            return ExternalIdentity(
                email="gh-user@quantlab.io", subject="gh-123", groups=()
            )
        return None


class _FakeSsoVerifier:
    def verify_assertion(self, assertion_token: str) -> ExternalIdentity | None:
        if assertion_token == "valid-sso-token":
            return ExternalIdentity(
                email="sso-user@quantlab.io",
                subject="oidc-999",
                groups=("benchmarks", "llm_team", "unknown_external_group"),
            )
        return None


def test_totp_setup_verify_login_and_disable(app: Flask, client: FlaskClient) -> None:
    create_user(
        app,
        "totp@quantlab.io",
        "correct-password-123",
        role_name="software_engineer",
    )
    csrf = client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    assert (
        client.post(
            "/api/suite/auth/login",
            json={"email": "totp@quantlab.io", "password": "correct-password-123"},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 200
    )

    csrf = client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    setup = client.post(
        "/api/suite/auth/2fa/setup", headers={"X-CSRF-Token": csrf}
    ).get_json()
    secret = setup["secret"]
    assert setup["otpauthUri"].startswith("otpauth://totp/")

    code = generate_totp_code(secret)
    verify_resp = client.post(
        "/api/suite/auth/2fa/verify",
        json={"code": code},
        headers={"X-CSRF-Token": csrf},
    )
    assert verify_resp.status_code == 200
    assert verify_resp.get_json()["enabled"] is True

    # Logout and verify login now requires totpCode
    client.post("/api/suite/auth/logout", headers={"X-CSRF-Token": csrf})
    anon_csrf = client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    no_code = client.post(
        "/api/suite/auth/login",
        json={"email": "totp@quantlab.io", "password": "correct-password-123"},
        headers={"X-CSRF-Token": anon_csrf},
    )
    assert no_code.status_code == 401
    assert no_code.get_json()["detail"]["code"] == "totp_required"

    with_code = client.post(
        "/api/suite/auth/login",
        json={
            "email": "totp@quantlab.io",
            "password": "correct-password-123",
            "totpCode": generate_totp_code(secret),
        },
        headers={"X-CSRF-Token": anon_csrf},
    )
    assert with_code.status_code == 200

    # Non-admin can disable 2FA with valid code
    authed_csrf = client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    disable_resp = client.post(
        "/api/suite/auth/2fa/disable",
        json={"code": generate_totp_code(secret)},
        headers={"X-CSRF-Token": authed_csrf},
    )
    assert disable_resp.status_code == 200
    assert disable_resp.get_json()["enabled"] is False


def test_admin_cannot_disable_2fa_when_required(
    client: FlaskClient, login: LoginFactory
) -> None:
    admin = login(role_name="admin")
    setup = client.post("/api/suite/auth/2fa/setup", headers=admin.headers).get_json()
    code = generate_totp_code(setup["secret"])
    assert (
        client.post(
            "/api/suite/auth/2fa/verify",
            json={"code": code},
            headers=admin.headers,
        ).status_code
        == 200
    )

    disable_resp = client.post(
        "/api/suite/auth/2fa/disable",
        json={"code": code},
        headers=admin.headers,
    )
    assert disable_resp.status_code == 409
    assert disable_resp.get_json()["detail"]["code"] == "admin_2fa_required"


def test_air_gapped_mode_blocks_external_oauth_sso_and_2fa_setup(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    cur: Settings = app.extensions["suite_settings"]
    app.extensions["suite_settings"] = Settings(
        suite_database_url=cur.suite_database_url,
        redis_url=cur.redis_url,
        allowed_origin=cur.allowed_origin,
        air_gapped=True,
        require_admin_2fa=True,
    )
    policy = client.get("/api/suite/auth/security/policy").get_json()
    assert policy["airGapped"] is True
    assert policy["githubOauthEnabled"] is False
    assert policy["ssoEnabled"] is False

    admin = login(role_name="admin")
    assert (
        client.post("/api/suite/auth/2fa/setup", headers=admin.headers).status_code
        == 403
    )

    csrf = client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    assert (
        client.post(
            "/api/suite/auth/oauth/github",
            json={"code": "valid-gh-code"},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/suite/auth/sso/login",
            json={"assertionToken": "valid-sso-token"},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 403
    )


def test_github_oauth_and_sso_login_provision_users_and_sync_groups(
    app: Flask, client: FlaskClient
) -> None:
    app.extensions["github_oauth_client"] = _FakeGitHubClient()
    app.extensions["sso_verifier"] = _FakeSsoVerifier()

    csrf = client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    gh_resp = client.post(
        "/api/suite/auth/oauth/github",
        json={"code": "valid-gh-code"},
        headers={"X-CSRF-Token": csrf},
    )
    assert gh_resp.status_code == 200
    assert gh_resp.get_json()["email"] == "gh-user@quantlab.io"

    sso_client = app.test_client()
    sso_csrf = sso_client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    sso_resp = sso_client.post(
        "/api/suite/auth/sso/login",
        json={"assertionToken": "valid-sso-token"},
        headers={"X-CSRF-Token": sso_csrf},
    )
    assert sso_resp.status_code == 200
    body = sso_resp.get_json()
    assert body["email"] == "sso-user@quantlab.io"
    assert body["groups"] == ["benchmarks", "llm_team"]
