import uuid
from typing import TypedDict

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.suite.roles.catalogue import PERMISSIONS
from conftest import Login, LoginFactory, assign_role

ROLES = "/api/suite/roles"


class RoleJson(TypedDict):
    id: str
    name: str
    description: str | None
    isSystem: bool
    permissions: list[str]
    createdAt: str
    updatedAt: str


@pytest.fixture
def manager(login: LoginFactory) -> Login:
    return login(role_name="admin")


def _role_id(client: FlaskClient, name: str) -> str:
    items = client.get(ROLES, query_string={"limit": 100}).get_json()["items"]
    return str(next(r["id"] for r in items if r["name"] == name))


def _create(client: FlaskClient, login: Login, **body: object) -> RoleJson:
    payload = {"name": "auditor", "permissions": ["users:manage"], **body}
    response = client.post(ROLES, json=payload, headers=login.headers)
    assert response.status_code == 201, response.get_json()
    data: RoleJson = response.get_json()
    return data


# --- permissions catalogue ---------------------------------------------------


def test_list_permissions_given_manager_returns_catalogue(
    client: FlaskClient, manager: Login
) -> None:
    response = client.get("/api/suite/permissions")
    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == len(PERMISSIONS)
    assert {p["name"] for p in body["items"]} == set(PERMISSIONS)
    uuid.UUID(body["items"][0]["id"])


def test_list_permissions_given_limit_and_offset_returns_page(
    client: FlaskClient, manager: Login
) -> None:
    body = client.get("/api/suite/permissions?limit=1&offset=1").get_json()
    assert len(body["items"]) == 1
    assert body["total"] == len(PERMISSIONS)


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1", "limit=abc"])
def test_list_permissions_given_invalid_query_returns_422(
    client: FlaskClient, manager: Login, query: str
) -> None:
    response = client.get(f"/api/suite/permissions?{query}")
    assert response.status_code == 422
    assert response.get_json()["detail"][0]["loc"][0] == "query"


# --- list / get --------------------------------------------------------------


def test_list_roles_given_manager_returns_system_roles(
    client: FlaskClient, manager: Login
) -> None:
    body = client.get(ROLES).get_json()
    names = {r["name"] for r in body["items"]}
    assert {"admin", "software_engineer", "fdaie", "stakeholder", "sistemista"} <= names
    assert body["total"] == len(body["items"])
    admin = next(r for r in body["items"] if r["name"] == "admin")
    assert admin["isSystem"] is True
    assert set(admin["permissions"]) == set(PERMISSIONS)
    assert {"id", "description", "createdAt", "updatedAt"} <= admin.keys()


def test_list_roles_given_limit_returns_page_and_full_total(
    client: FlaskClient, manager: Login
) -> None:
    body = client.get(f"{ROLES}?limit=2&offset=0").get_json()
    assert len(body["items"]) == 2
    assert body["total"] >= 5


def test_get_role_given_existing_id_returns_role(
    client: FlaskClient, manager: Login
) -> None:
    created = _create(client, manager, description="Reads audits")
    response = client.get(f"{ROLES}/{created['id']}")
    assert response.status_code == 200
    body = response.get_json()
    assert body == created
    assert body["description"] == "Reads audits"
    assert body["isSystem"] is False


def test_get_role_given_unknown_id_returns_404(
    client: FlaskClient, manager: Login
) -> None:
    response = client.get(f"{ROLES}/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "role_not_found"


def test_get_role_given_non_uuid_id_returns_422(
    client: FlaskClient, manager: Login
) -> None:
    response = client.get(f"{ROLES}/not-a-uuid")
    assert response.status_code == 422
    assert response.get_json()["detail"][0]["loc"] == ["path", "roleId"]


# --- create ------------------------------------------------------------------


def test_create_role_given_valid_body_returns_201_with_permissions(
    client: FlaskClient, manager: Login
) -> None:
    body = _create(client, manager, permissions=["roles:manage", "users:manage"])
    assert body["name"] == "auditor"
    assert body["isSystem"] is False
    assert body["description"] is None
    assert sorted(body["permissions"]) == ["roles:manage", "users:manage"]
    assert str(body["createdAt"]).endswith("Z")


def test_create_role_given_taken_name_returns_409(
    client: FlaskClient, manager: Login
) -> None:
    response = client.post(
        ROLES, json={"name": "admin", "permissions": []}, headers=manager.headers
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "role_name_taken"


def test_create_role_given_unknown_permission_returns_409(
    client: FlaskClient, manager: Login
) -> None:
    response = client.post(
        ROLES,
        json={"name": "auditor", "permissions": ["nukes:launch"]},
        headers=manager.headers,
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "unknown_permission"


@pytest.mark.parametrize(
    "body",
    [
        {"permissions": []},
        {"name": "auditor"},
        {"name": "A", "permissions": []},
        {"name": "Bad Name", "permissions": []},
        {"name": "x" * 51, "permissions": []},
        {"name": "auditor", "permissions": ["not-a-permission"]},
        {"name": "auditor", "permissions": ["users:manage", "users:manage"]},
        {"name": "auditor", "permissions": [], "description": "d" * 256},
        {"name": "auditor", "permissions": [], "isSystem": True},
    ],
)
def test_create_role_given_invalid_body_returns_422(
    client: FlaskClient, manager: Login, body: dict[str, object]
) -> None:
    response = client.post(ROLES, json=body, headers=manager.headers)
    assert response.status_code == 422
    assert response.get_json()["detail"][0]["loc"][0] == "body"


def test_create_role_given_non_json_body_returns_422(
    client: FlaskClient, manager: Login
) -> None:
    response = client.post(ROLES, data="nope", headers=manager.headers)
    assert response.status_code == 422


# --- update ------------------------------------------------------------------


def test_update_role_given_name_and_description_changes_only_those(
    client: FlaskClient, manager: Login
) -> None:
    created = _create(client, manager)
    response = client.patch(
        f"{ROLES}/{created['id']}",
        json={"name": "reviewer", "description": "Reviews"},
        headers=manager.headers,
    )
    assert response.status_code == 200
    body = response.get_json()
    assert (body["name"], body["description"]) == ("reviewer", "Reviews")
    assert body["permissions"] == ["users:manage"]


def test_update_role_given_permissions_replaces_whole_set(
    client: FlaskClient, manager: Login
) -> None:
    created = _create(client, manager, permissions=["users:manage", "suites:read"])
    response = client.patch(
        f"{ROLES}/{created['id']}",
        json={"permissions": ["roles:manage"]},
        headers=manager.headers,
    )
    assert response.status_code == 200
    assert response.get_json()["permissions"] == ["roles:manage"]
    assert response.get_json()["updatedAt"] >= created["updatedAt"]


def test_update_role_given_taken_name_returns_409(
    client: FlaskClient, manager: Login
) -> None:
    created = _create(client, manager)
    response = client.patch(
        f"{ROLES}/{created['id']}",
        json={"name": "stakeholder"},
        headers=manager.headers,
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "role_name_taken"


def test_update_role_given_unknown_permission_returns_409(
    client: FlaskClient, manager: Login
) -> None:
    created = _create(client, manager)
    response = client.patch(
        f"{ROLES}/{created['id']}",
        json={"permissions": ["nukes:launch"]},
        headers=manager.headers,
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "unknown_permission"


@pytest.mark.parametrize(
    "body",
    [{}, {"name": None}, {"permissions": None}, {"name": "Bad Name"}, {"extra": 1}],
)
def test_update_role_given_invalid_body_returns_422(
    client: FlaskClient, manager: Login, body: dict[str, object]
) -> None:
    created = _create(client, manager)
    response = client.patch(
        f"{ROLES}/{created['id']}", json=body, headers=manager.headers
    )
    assert response.status_code == 422


def test_update_role_given_unknown_id_returns_404(
    client: FlaskClient, manager: Login
) -> None:
    response = client.patch(
        f"{ROLES}/{uuid.uuid4()}", json={"description": "x"}, headers=manager.headers
    )
    assert response.status_code == 404


def test_update_role_given_non_uuid_id_returns_422(
    client: FlaskClient, manager: Login
) -> None:
    response = client.patch(
        f"{ROLES}/123", json={"description": "x"}, headers=manager.headers
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "body",
    [{"name": "superuser"}, {"permissions": ["users:manage"]}, {"permissions": []}],
)
def test_update_role_given_admin_rename_or_permission_loss_returns_409(
    client: FlaskClient, manager: Login, body: dict[str, object]
) -> None:
    response = client.patch(
        f"{ROLES}/{_role_id(client, 'admin')}", json=body, headers=manager.headers
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "admin_role_protected"


def test_update_role_given_admin_description_or_same_permissions_returns_200(
    client: FlaskClient, manager: Login
) -> None:
    response = client.patch(
        f"{ROLES}/{_role_id(client, 'admin')}",
        json={
            "name": "admin",
            "description": "Everything",
            "permissions": list(PERMISSIONS),
        },
        headers=manager.headers,
    )
    assert response.status_code == 200
    assert set(response.get_json()["permissions"]) == set(PERMISSIONS)


def test_update_role_given_system_role_rename_returns_409(
    client: FlaskClient, manager: Login
) -> None:
    response = client.patch(
        f"{ROLES}/{_role_id(client, 'stakeholder')}",
        json={"name": "viewer"},
        headers=manager.headers,
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "system_role_protected"


def test_update_role_given_system_role_permissions_returns_200(
    client: FlaskClient, manager: Login
) -> None:
    response = client.patch(
        f"{ROLES}/{_role_id(client, 'stakeholder')}",
        json={"permissions": ["suites:read", "suites:run"]},
        headers=manager.headers,
    )
    assert response.status_code == 200
    assert response.get_json()["permissions"] == ["suites:read", "suites:run"]


# --- delete ------------------------------------------------------------------


def test_delete_role_given_unused_custom_role_returns_204_and_removes_it(
    client: FlaskClient, manager: Login
) -> None:
    created = _create(client, manager)
    response = client.delete(f"{ROLES}/{created['id']}", headers=manager.headers)
    assert response.status_code == 204
    assert response.data == b""
    assert client.get(f"{ROLES}/{created['id']}").status_code == 404


def test_delete_role_given_role_assigned_to_user_returns_409(
    app: Flask, client: FlaskClient, manager: Login
) -> None:
    created = _create(client, manager)
    assign_role(app, uuid.UUID(created["id"]))
    response = client.delete(f"{ROLES}/{created['id']}", headers=manager.headers)
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "role_in_use"


def test_delete_role_given_admin_returns_409(
    client: FlaskClient, manager: Login
) -> None:
    response = client.delete(
        f"{ROLES}/{_role_id(client, 'admin')}", headers=manager.headers
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "admin_role_protected"


@pytest.mark.parametrize(
    "name", ["software_engineer", "fdaie", "stakeholder", "sistemista"]
)
def test_delete_role_given_system_role_returns_409(
    client: FlaskClient, manager: Login, name: str
) -> None:
    response = client.delete(
        f"{ROLES}/{_role_id(client, name)}", headers=manager.headers
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "system_role_protected"


def test_delete_role_given_unknown_id_returns_404(
    client: FlaskClient, manager: Login
) -> None:
    response = client.delete(f"{ROLES}/{uuid.uuid4()}", headers=manager.headers)
    assert response.status_code == 404


def test_delete_role_given_non_uuid_id_returns_422(
    client: FlaskClient, manager: Login
) -> None:
    response = client.delete(f"{ROLES}/nope", headers=manager.headers)
    assert response.status_code == 422
