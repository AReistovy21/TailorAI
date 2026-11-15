import uuid

from flask import Flask
from flask.testing import FlaskClient

from conftest import LoginFactory

API_KEYS = "/api/suite/api-keys"


def test_list_api_keys_given_no_session_returns_401(client: FlaskClient) -> None:
    assert client.get(API_KEYS).status_code == 401


def test_create_list_and_revoke_api_key(
    client: FlaskClient, login: LoginFactory
) -> None:
    user = login(role_name="software_engineer")

    create_resp = client.post(
        API_KEYS,
        json={"name": "CI Runner", "expiresInDays": 30},
        headers=user.headers,
    )
    assert create_resp.status_code == 201
    created = create_resp.get_json()
    raw_key = created["rawKey"]
    assert raw_key.startswith("tai_")
    assert created["keyPrefix"] == raw_key[:12]
    assert created["expiresAt"] is not None

    list_resp = client.get(API_KEYS)
    assert list_resp.status_code == 200
    items = list_resp.get_json()["items"]
    assert len(items) == 1
    assert "rawKey" not in items[0]
    assert "keyHash" not in items[0]

    del_resp = client.delete(f"{API_KEYS}/{created['id']}", headers=user.headers)
    assert del_resp.status_code == 204


def test_api_key_authenticates_stateless_client_and_revocation_blocks_it(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    admin = login(role_name="admin")
    created = client.post(
        API_KEYS, json={"name": "Automation"}, headers=admin.headers
    ).get_json()
    raw_key = created["rawKey"]

    bot = app.test_client()
    me_resp = bot.get(
        "/api/suite/auth/me", headers={"Authorization": f"Bearer {raw_key}"}
    )
    assert me_resp.status_code == 200
    assert me_resp.get_json()["id"] == str(admin.user_id)

    # Mutating Suite request with API key works without X-CSRF-Token
    group_resp = bot.post(
        "/api/suite/groups",
        json={"name": "bot_created_group"},
        headers={"X-API-Key": raw_key},
    )
    assert group_resp.status_code == 201

    # Revoking the key immediately blocks subsequent API key requests
    assert (
        client.delete(f"{API_KEYS}/{created['id']}", headers=admin.headers).status_code
        == 204
    )
    assert (
        bot.get(
            "/api/suite/auth/me", headers={"Authorization": f"Bearer {raw_key}"}
        ).status_code
        == 401
    )


def test_revoke_api_key_given_other_owner_returns_404(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    first = login(role_name="software_engineer")
    created = client.post(
        API_KEYS, json={"name": "First Key"}, headers=first.headers
    ).get_json()

    second = login(role_name="software_engineer")
    resp = client.delete(f"{API_KEYS}/{created['id']}", headers=second.headers)
    assert resp.status_code == 404


def test_deactivate_user_revokes_all_user_api_keys(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    target = login(role_name="software_engineer")
    created = client.post(
        API_KEYS, json={"name": "Target Bot"}, headers=target.headers
    ).get_json()
    raw_key = created["rawKey"]

    admin = login(role_name="admin")
    patch_resp = client.patch(
        f"/api/suite/users/{target.user_id}",
        json={"isActive": False},
        headers=admin.headers,
    )
    assert patch_resp.status_code == 200

    bot = app.test_client()
    assert (
        bot.get(
            "/api/suite/auth/me", headers={"Authorization": f"Bearer {raw_key}"}
        ).status_code
        == 401
    )
    assert uuid.UUID(created["id"])
