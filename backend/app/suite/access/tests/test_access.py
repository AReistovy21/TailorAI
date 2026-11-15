import uuid

import pytest
from flask import Blueprint, Flask
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from app.core.sessions import SESSION_COOKIE, SessionData
from app.suite.access.decorators import (
    GUARD_ATTRIBUTE,
    PUBLIC_ATTRIBUTE,
    require_group,
    require_permission,
)
from conftest import FakeSessionStore, LoginFactory, assign_role, sign_in

ENDPOINTS = [
    ("GET", "/api/suite/permissions"),
    ("GET", "/api/suite/roles"),
    ("POST", "/api/suite/roles"),
    ("GET", f"/api/suite/roles/{uuid.uuid4()}"),
    ("PATCH", f"/api/suite/roles/{uuid.uuid4()}"),
    ("DELETE", f"/api/suite/roles/{uuid.uuid4()}"),
]
MUTATIONS = [(m, p) for m, p in ENDPOINTS if m != "GET"]
BODY = {"name": "auditor", "permissions": []}


def _call(
    client: FlaskClient, method: str, path: str, headers: dict[str, str] | None = None
) -> TestResponse:
    return client.open(
        path, method=method, json=BODY if method != "GET" else None, headers=headers
    )


# --- 401 ---------------------------------------------------------------------


@pytest.mark.parametrize(("method", "path"), ENDPOINTS)
def test_endpoint_given_no_session_cookie_returns_401(
    client: FlaskClient, method: str, path: str
) -> None:
    response = _call(client, method, path)
    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


@pytest.mark.parametrize(("method", "path"), ENDPOINTS)
def test_endpoint_given_unknown_session_id_returns_401(
    client: FlaskClient, method: str, path: str
) -> None:
    client.set_cookie(SESSION_COOKIE, "forged")
    assert _call(client, method, path).status_code == 401


def test_endpoint_given_session_of_missing_user_returns_401(
    client: FlaskClient, session_store: FakeSessionStore
) -> None:
    sign_in(client, session_store, uuid.uuid4(), uuid.uuid4())
    assert client.get("/api/suite/roles").status_code == 401


def test_endpoint_given_corrupt_session_value_returns_401(
    client: FlaskClient, session_store: FakeSessionStore
) -> None:
    session_store.values["suite:session:abc"] = "{not json"
    client.set_cookie(SESSION_COOKIE, "abc")
    assert client.get("/api/suite/roles").status_code == 401


def test_endpoint_given_inactive_user_with_permission_returns_401(
    client: FlaskClient, login: LoginFactory
) -> None:
    login(role_name="admin", is_active=False)
    assert client.get("/api/suite/roles").status_code == 401


# --- 403 permission ----------------------------------------------------------


@pytest.mark.parametrize(("method", "path"), ENDPOINTS)
def test_endpoint_given_role_without_roles_manage_returns_403(
    client: FlaskClient, login: LoginFactory, method: str, path: str
) -> None:
    session = login(["users:manage", "suites:read", "suites:run", "quantizers:approve"])
    response = _call(client, method, path, session.headers)
    assert response.status_code == 403
    assert response.get_json()["detail"]["code"] == "permission_denied"


@pytest.mark.parametrize(
    "name", ["software_engineer", "fdaie", "stakeholder", "sistemista"]
)
def test_endpoint_given_non_admin_system_role_returns_403(
    client: FlaskClient, login: LoginFactory, name: str
) -> None:
    login(role_name=name)
    assert client.get("/api/suite/roles").status_code == 403


def test_endpoint_given_custom_role_with_roles_manage_returns_200(
    client: FlaskClient, login: LoginFactory
) -> None:
    login(["roles:manage"])
    assert client.get("/api/suite/roles").status_code == 200


def test_endpoint_given_403_create_does_not_store_role(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login(["users:manage"])
    assert (
        client.post("/api/suite/roles", json=BODY, headers=session.headers).status_code
        == 403
    )
    login(role_name="admin")
    names = [
        r["name"] for r in client.get("/api/suite/roles?limit=100").get_json()["items"]
    ]
    assert "auditor" not in names


# --- CSRF --------------------------------------------------------------------


@pytest.mark.parametrize(("method", "path"), MUTATIONS)
def test_mutation_given_missing_csrf_header_returns_403(
    client: FlaskClient, login: LoginFactory, method: str, path: str
) -> None:
    login(role_name="admin")
    response = _call(client, method, path)
    assert response.status_code == 403
    assert response.get_json()["detail"]["code"] == "csrf_invalid"


@pytest.mark.parametrize(("method", "path"), MUTATIONS)
def test_mutation_given_wrong_csrf_header_returns_403(
    client: FlaskClient, login: LoginFactory, method: str, path: str
) -> None:
    login(role_name="admin")
    response = _call(client, method, path, {"X-CSRF-Token": "wrong"})
    assert response.status_code == 403


# --- configured roles take effect immediately, by permission not name ---------


def test_role_created_via_api_given_assigned_user_grants_access_immediately(
    client: FlaskClient,
    login: LoginFactory,
    session_store: FakeSessionStore,
    app: Flask,
) -> None:
    admin = login(role_name="admin")
    created = client.post(
        "/api/suite/roles",
        json={"name": "role_admins", "permissions": ["roles:manage"]},
        headers=admin.headers,
    ).get_json()
    user_id = assign_role(app, uuid.UUID(created["id"]))
    sign_in(client, session_store, user_id, uuid.UUID(created["id"]))
    assert client.get("/api/suite/roles").status_code == 200


def test_role_edited_via_api_given_permission_removed_denies_immediately(
    client: FlaskClient, login: LoginFactory, session_store: FakeSessionStore
) -> None:
    member = login(["roles:manage"])
    assert client.get("/api/suite/roles").status_code == 200
    response = client.patch(
        f"/api/suite/roles/{member.role_id}",
        json={"permissions": []},
        headers=member.headers,
    )
    assert response.status_code == 200
    assert client.get("/api/suite/roles").status_code == 403


def test_endpoint_given_group_named_admin_without_permission_returns_403(
    client: FlaskClient, login: LoginFactory
) -> None:
    login([], groups=["admin"])
    assert client.get("/api/suite/roles").status_code == 403


# --- @require_group ----------------------------------------------------------


@pytest.fixture
def group_client(app: Flask) -> FlaskClient:
    blueprint = Blueprint("group_probe", __name__, url_prefix="/api/suite/probe")

    @blueprint.post("/benchmarks")
    @require_group("benchmarks")
    async def probe() -> dict[str, bool]:
        return {"ok": True}

    app.register_blueprint(blueprint)
    return app.test_client()


def test_require_group_given_member_returns_200(
    group_client: FlaskClient, session_store: FakeSessionStore, login: LoginFactory
) -> None:
    member = login([], groups=["benchmarks"])
    _copy_session(group_client, session_store, member.user_id, member.csrf)
    response = group_client.post("/api/suite/probe/benchmarks", headers=member.headers)
    assert response.status_code == 200


def test_require_group_given_non_member_returns_403(
    group_client: FlaskClient, session_store: FakeSessionStore, login: LoginFactory
) -> None:
    other = login(["roles:manage"], groups=["other"])
    _copy_session(group_client, session_store, other.user_id, other.csrf)
    response = group_client.post("/api/suite/probe/benchmarks", headers=other.headers)
    assert response.status_code == 403
    assert response.get_json()["detail"]["code"] == "permission_denied"


def test_require_group_given_no_session_returns_401(group_client: FlaskClient) -> None:
    assert group_client.post("/api/suite/probe/benchmarks").status_code == 401


def _copy_session(
    client: FlaskClient, store: FakeSessionStore, user_id: uuid.UUID, csrf: str
) -> None:
    store.put("probe", SessionData(user_id=user_id, csrf_token=csrf))
    client.set_cookie(SESSION_COOKIE, "probe")


# --- every Suite endpoint is guarded -------------------------------------------


def test_every_suite_route_given_url_map_is_guarded_or_public(app: Flask) -> None:
    suite_endpoints = {
        rule.endpoint
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith("/api/suite/")
    }
    assert suite_endpoints
    unguarded = [
        endpoint
        for endpoint in suite_endpoints
        if not getattr(app.view_functions[endpoint], GUARD_ATTRIBUTE, False)
        and not getattr(app.view_functions[endpoint], PUBLIC_ATTRIBUTE, False)
    ]
    assert unguarded == []


def test_require_permission_given_malformed_permission_raises() -> None:
    with pytest.raises(ValueError):
        require_permission("roles")
