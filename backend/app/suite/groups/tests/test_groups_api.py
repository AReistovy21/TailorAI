import uuid
from typing import TypedDict

import pytest
from flask.testing import FlaskClient

from app.suite.groups.catalogue import SYSTEM_GROUPS
from conftest import Login, LoginFactory

GROUPS = "/api/suite/groups"


class GroupMemberJson(TypedDict):
    id: str
    email: str
    role: str
    isActive: bool


class GroupJson(TypedDict):
    id: str
    name: str
    description: str | None
    isSystem: bool
    memberCount: int
    createdAt: str
    updatedAt: str


class GroupDetailJson(GroupJson):
    members: list[GroupMemberJson]


@pytest.fixture
def manager(login: LoginFactory) -> Login:
    return login(role_name="admin")


def _group_id(client: FlaskClient, name: str) -> str:
    items = client.get(GROUPS, query_string={"limit": 100}).get_json()["items"]
    return str(next(g["id"] for g in items if g["name"] == name))


def _create(client: FlaskClient, login: Login, **body: object) -> GroupDetailJson:
    payload = {"name": "research_team", "description": "Research squad", **body}
    response = client.post(GROUPS, json=payload, headers=login.headers)
    assert response.status_code == 201, response.get_json()
    data: GroupDetailJson = response.get_json()
    return data


# --- auth / permissions ------------------------------------------------------


def test_list_groups_given_no_session_returns_401(client: FlaskClient) -> None:
    assert client.get(GROUPS).status_code == 401


def test_list_groups_given_no_permission_returns_403(
    client: FlaskClient, login: LoginFactory
) -> None:
    login(role_name="software_engineer")
    assert client.get(GROUPS).status_code == 403


def test_create_group_given_no_permission_returns_403(
    client: FlaskClient, login: LoginFactory
) -> None:
    other = login(role_name="software_engineer")
    response = client.post(GROUPS, json={"name": "custom_team"}, headers=other.headers)
    assert response.status_code == 403


# --- list / get --------------------------------------------------------------


def test_list_groups_given_manager_returns_system_groups(
    client: FlaskClient, manager: Login
) -> None:
    response = client.get(GROUPS)
    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == len(SYSTEM_GROUPS)
    assert {g["name"] for g in body["items"]} == set(SYSTEM_GROUPS)
    assert all(g["isSystem"] is True for g in body["items"])


def test_get_group_given_unknown_id_returns_404(
    client: FlaskClient, manager: Login
) -> None:
    response = client.get(f"{GROUPS}/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "group_not_found"


def test_get_group_given_bad_uuid_returns_422(
    client: FlaskClient, manager: Login
) -> None:
    response = client.get(f"{GROUPS}/not-a-uuid")
    assert response.status_code == 422


# --- create / update / delete ------------------------------------------------


def test_create_group_given_valid_payload_returns_201(
    client: FlaskClient, manager: Login
) -> None:
    created = _create(client, manager)
    assert created["name"] == "research_team"
    assert created["description"] == "Research squad"
    assert created["isSystem"] is False
    assert created["memberCount"] == 0
    assert created["members"] == []


def test_create_group_given_duplicate_name_returns_409(
    client: FlaskClient, manager: Login
) -> None:
    _create(client, manager, name="alpha_team")
    response = client.post(GROUPS, json={"name": "alpha_team"}, headers=manager.headers)
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "group_name_taken"


def test_create_group_given_invalid_name_returns_422(
    client: FlaskClient, manager: Login
) -> None:
    response = client.post(
        GROUPS, json={"name": "Invalid Name!"}, headers=manager.headers
    )
    assert response.status_code == 422


def test_update_group_given_custom_group_updates_name_and_description(
    client: FlaskClient, manager: Login
) -> None:
    created = _create(client, manager)
    response = client.patch(
        f"{GROUPS}/{created['id']}",
        json={"name": "renamed_team", "description": "Updated"},
        headers=manager.headers,
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["name"] == "renamed_team"
    assert body["description"] == "Updated"


def test_update_group_given_system_group_rename_returns_409(
    client: FlaskClient, manager: Login
) -> None:
    system_id = _group_id(client, "benchmarks")
    response = client.patch(
        f"{GROUPS}/{system_id}",
        json={"name": "benchmarks_v2"},
        headers=manager.headers,
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "system_group_protected"


def test_update_group_given_system_group_description_updates_description(
    client: FlaskClient, manager: Login
) -> None:
    system_id = _group_id(client, "benchmarks")
    response = client.patch(
        f"{GROUPS}/{system_id}",
        json={"description": "Nuova descrizione"},
        headers=manager.headers,
    )
    assert response.status_code == 200
    assert response.get_json()["description"] == "Nuova descrizione"


def test_delete_group_given_system_group_returns_409(
    client: FlaskClient, manager: Login
) -> None:
    system_id = _group_id(client, "benchmarks")
    response = client.delete(f"{GROUPS}/{system_id}", headers=manager.headers)
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "system_group_protected"


def test_delete_group_given_empty_custom_group_returns_204(
    client: FlaskClient, manager: Login
) -> None:
    created = _create(client, manager)
    response = client.delete(f"{GROUPS}/{created['id']}", headers=manager.headers)
    assert response.status_code == 204
    assert client.get(f"{GROUPS}/{created['id']}").status_code == 404


# --- members -----------------------------------------------------------------


def test_group_members_given_add_and_remove_updates_members_and_blocks_delete(
    client: FlaskClient, login: LoginFactory
) -> None:
    member = login(role_name="software_engineer")
    admin = login(role_name="admin")
    created = _create(client, admin)

    add_resp = client.post(
        f"{GROUPS}/{created['id']}/members",
        json={"userId": str(member.user_id)},
        headers=admin.headers,
    )
    assert add_resp.status_code == 200
    detail = add_resp.get_json()
    assert detail["memberCount"] == 1
    assert [m["id"] for m in detail["members"]] == [str(member.user_id)]

    # Group with members cannot be deleted
    del_in_use = client.delete(f"{GROUPS}/{created['id']}", headers=admin.headers)
    assert del_in_use.status_code == 409
    assert del_in_use.get_json()["detail"]["code"] == "group_in_use"

    # Remove member -> 204, then group can be deleted
    rem_resp = client.delete(
        f"{GROUPS}/{created['id']}/members/{member.user_id}",
        headers=admin.headers,
    )
    assert rem_resp.status_code == 204

    del_ok = client.delete(f"{GROUPS}/{created['id']}", headers=admin.headers)
    assert del_ok.status_code == 204
