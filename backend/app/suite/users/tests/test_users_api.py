"""PATCH /api/suite/users/{userId} (TAILOR-46)."""

import uuid

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select
from werkzeug.test import TestResponse

from app.suite.users.models import Group
from conftest import LoginFactory, create_user, run, sessionmaker_of

PASSWORD = "Password123!"


def _patch(
    client: FlaskClient, user_id: uuid.UUID | str, body: object, csrf: str
) -> TestResponse:
    return client.patch(
        f"/api/suite/users/{user_id}", json=body, headers={"X-CSRF-Token": csrf}
    )


def _add_groups(app: Flask, *names: str) -> None:
    async def _add() -> None:
        async with sessionmaker_of(app)() as session:
            existing = {
                g.name
                for g in await session.scalars(
                    select(Group).where(Group.name.in_(names))
                )
            }
            session.add_all(Group(name=name) for name in names if name not in existing)
            await session.commit()

    run(_add())


def _browser_login(app: Flask, email: str) -> FlaskClient:
    """A separate client that logged in through the API."""
    browser = app.test_client()
    token = browser.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    response = browser.post(
        "/api/suite/auth/login",
        json={"email": email, "password": PASSWORD},
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 200
    return browser


@pytest.fixture
def target(app: Flask) -> uuid.UUID:
    return create_user(app, "eng@quantlab.io", PASSWORD, role_name="stakeholder")


def test_patch_given_role_name_changes_role_and_permissions(
    client: FlaskClient, login: LoginFactory, target: uuid.UUID
) -> None:
    admin = login(role_name="admin")

    response = _patch(client, target, {"role": "software_engineer"}, admin.csrf)

    assert response.status_code == 200
    body = response.get_json()
    assert body["id"] == str(target)
    assert body["role"] == "software_engineer"
    assert body["permissions"] == ["jobs:read", "suites:read", "suites:run"]


def test_patch_given_groups_replaces_whole_set(
    app: Flask, client: FlaskClient, login: LoginFactory, target: uuid.UUID
) -> None:
    _add_groups(app, "llm_team", "vision_team")
    admin = login(role_name="admin")
    _patch(client, target, {"groups": ["llm_team", "vision_team"]}, admin.csrf)

    response = _patch(client, target, {"groups": ["vision_team"]}, admin.csrf)

    assert response.status_code == 200
    assert response.get_json()["groups"] == ["vision_team"]
    assert response.get_json()["role"] == "stakeholder"


def test_patch_given_deactivation_revokes_sessions_and_next_request_is_401(
    app: Flask, client: FlaskClient, login: LoginFactory, target: uuid.UUID
) -> None:
    first, second = (_browser_login(app, "eng@quantlab.io") for _ in range(2))
    assert first.get("/api/suite/auth/me").status_code == 200
    admin = login(role_name="admin")

    response = _patch(client, target, {"isActive": False}, admin.csrf)

    assert response.status_code == 200
    assert response.get_json()["isActive"] is False
    for browser in (first, second):
        me = browser.get("/api/suite/auth/me")
        assert me.status_code == 401
        assert me.get_json()["detail"]["code"] == "not_authenticated"


def test_patch_given_reactivation_allows_login_again(
    app: Flask, client: FlaskClient, login: LoginFactory, target: uuid.UUID
) -> None:
    admin = login(role_name="admin")
    _patch(client, target, {"isActive": False}, admin.csrf)
    assert _patch(client, target, {"isActive": True}, admin.csrf).status_code == 200
    _browser_login(app, "eng@quantlab.io")


@pytest.mark.parametrize("body", [{"role": "stakeholder"}, {"groups": []}])
def test_patch_given_own_role_or_groups_returns_403(
    client: FlaskClient, login: LoginFactory, body: dict[str, object]
) -> None:
    admin = login(role_name="admin")

    response = _patch(client, admin.user_id, body, admin.csrf)

    assert response.status_code == 403
    assert response.get_json()["detail"]["code"] == "cannot_modify_self"
    assert client.get("/api/suite/auth/me").get_json()["role"] == "admin"


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"role": "ghost_role"}, "unknown_role"),
        ({"groups": ["ghosts"]}, "unknown_group"),
    ],
)
def test_patch_given_unknown_name_returns_409_and_changes_nothing(
    client: FlaskClient,
    login: LoginFactory,
    target: uuid.UUID,
    body: dict[str, object],
    code: str,
) -> None:
    admin = login(role_name="admin")

    response = _patch(client, target, body, admin.csrf)

    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == code


def test_patch_given_unknown_user_returns_404(
    client: FlaskClient, login: LoginFactory
) -> None:
    admin = login(role_name="admin")
    response = _patch(client, uuid.uuid4(), {"isActive": False}, admin.csrf)
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "user_not_found"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"role": None},
        {"groups": None},
        {"isActive": None},
        {"groups": ["llm_team", "llm_team"]},
        {"role": "Bad Role"},
        {"email": "x@y.io"},
        None,
    ],
)
def test_patch_given_invalid_body_returns_422(
    client: FlaskClient, login: LoginFactory, target: uuid.UUID, body: object
) -> None:
    admin = login(role_name="admin")
    assert _patch(client, target, body, admin.csrf).status_code == 422


def test_patch_given_bad_uuid_returns_422(
    client: FlaskClient, login: LoginFactory
) -> None:
    admin = login(role_name="admin")
    response = _patch(client, "not-a-uuid", {"isActive": False}, admin.csrf)
    assert response.status_code == 422
    assert response.get_json()["detail"][0]["loc"] == ["path", "userId"]


# --- RBAC: 401 / 403 without payload ----------------------------------------


def test_patch_given_no_session_returns_401(
    client: FlaskClient, target: uuid.UUID
) -> None:
    response = client.patch(f"/api/suite/users/{target}", json={"isActive": False})
    assert response.status_code == 401
    assert response.get_json() == {
        "detail": {"code": "not_authenticated", "message": "Sign in first"}
    }


def test_patch_given_no_users_manage_returns_403_and_changes_nothing(
    client: FlaskClient, login: LoginFactory, target: uuid.UUID
) -> None:
    other = login(role_name="software_engineer")

    response = _patch(client, target, {"isActive": False}, other.csrf)

    assert response.status_code == 403
    assert response.get_json() == {
        "detail": {"code": "permission_denied", "message": "You do not have access"}
    }


def test_patch_given_no_csrf_token_returns_403(
    client: FlaskClient, login: LoginFactory, target: uuid.UUID
) -> None:
    login(role_name="admin")
    response = client.patch(f"/api/suite/users/{target}", json={"isActive": False})
    assert response.status_code == 403
    assert response.get_json()["detail"]["code"] == "csrf_invalid"


# --- GET / POST /api/suite/users ---------------------------------------------


def test_list_users_given_admin_returns_paginated_users(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    create_user(app, "a@quantlab.io", "secret123", role_name="software_engineer")
    create_user(app, "b@quantlab.io", "secret123", role_name="stakeholder")
    login(role_name="admin")

    response = client.get("/api/suite/users?limit=2&offset=0")

    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == 3
    assert len(body["items"]) == 2


def test_list_users_given_no_permission_returns_403(
    client: FlaskClient, login: LoginFactory
) -> None:
    login(role_name="software_engineer")
    assert client.get("/api/suite/users").status_code == 403


def test_create_user_given_valid_payload_returns_201_and_allows_login(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    _add_groups(app, "llm_team")
    admin = login(role_name="admin")

    response = client.post(
        "/api/suite/users",
        json={
            "email": "new.eng@quantlab.io",
            "password": "strong-password-1",
            "role": "software_engineer",
            "groups": ["llm_team"],
            "isActive": True,
        },
        headers={"X-CSRF-Token": admin.csrf},
    )

    assert response.status_code == 201
    body = response.get_json()
    assert body["email"] == "new.eng@quantlab.io"
    assert body["role"] == "software_engineer"
    assert body["groups"] == ["llm_team"]
    assert body["isActive"] is True


def test_create_user_given_duplicate_email_returns_409(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    create_user(app, "dup@quantlab.io", "secret123")
    admin = login(role_name="admin")

    response = client.post(
        "/api/suite/users",
        json={
            "email": "DUP@quantlab.io",
            "password": "strong-password-1",
            "role": "software_engineer",
        },
        headers={"X-CSRF-Token": admin.csrf},
    )

    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "email_taken"


def test_create_user_given_no_users_manage_returns_403(
    client: FlaskClient, login: LoginFactory
) -> None:
    other = login(role_name="software_engineer")
    response = client.post(
        "/api/suite/users",
        json={
            "email": "blocked@quantlab.io",
            "password": "strong-password-1",
            "role": "software_engineer",
        },
        headers={"X-CSRF-Token": other.csrf},
    )
    assert response.status_code == 403
    assert response.get_json()["detail"]["code"] == "permission_denied"
