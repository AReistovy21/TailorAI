from werkzeug.security import check_password_hash

from quantlab.db import get_db

EMAIL, PASSWORD = "admin@quantlab.io", "Password123!"


def create_admin(runner, email=EMAIL, password=PASSWORD):
    return runner.invoke(args=["create-admin", "--email", email, "--password", password])


def test_create_admin_stores_admin_with_hashed_password(app, runner):
    result = create_admin(runner)
    assert result.exit_code == 0, result.output
    with app.app_context():
        row = get_db().execute("SELECT email, password_hash, role FROM users").fetchone()
    assert row["email"] == EMAIL
    assert row["role"] == "admin"
    assert row["password_hash"] != PASSWORD
    assert check_password_hash(row["password_hash"], PASSWORD)


def test_create_admin_rejects_duplicate_email(runner):
    create_admin(runner)
    result = create_admin(runner)
    assert result.exit_code != 0
    assert "already exists" in result.output


def test_login_sets_httponly_session_cookie_and_me_returns_admin(runner, client):
    create_admin(runner)
    resp = client.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert resp.status_code == 200
    cookie = resp.headers["Set-Cookie"]
    assert "session=" in cookie and "HttpOnly" in cookie
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json() == {"user": {"id": 1, "email": EMAIL, "role": "admin"}}


def test_login_wrong_password_is_401(runner, client):
    create_admin(runner)
    resp = client.post("/api/auth/login", json={"email": EMAIL, "password": "nope"})
    assert resp.status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_login_without_body_is_400(client):
    assert client.post("/api/auth/login", data="x").status_code == 400


def test_me_unauthenticated_is_401(client):
    assert client.get("/api/auth/me").status_code == 401


def test_catalog_unauthenticated_is_401_without_payload(client):
    resp = client.get("/api/catalog")
    assert resp.status_code == 401
    assert "items" not in resp.get_json()


def test_catalog_without_authorized_role_is_403_without_payload(app, client):
    from werkzeug.security import generate_password_hash

    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO users (email, password_hash, role) VALUES (?, ?, ?)",
            ("guest@quantlab.io", generate_password_hash(PASSWORD), "guest"),
        )
        db.commit()
    client.post("/api/auth/login", json={"email": "guest@quantlab.io", "password": PASSWORD})
    resp = client.get("/api/catalog")
    assert resp.status_code == 403
    assert "items" not in resp.get_json()


def test_catalog_admin_is_200(runner, client):
    create_admin(runner)
    client.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    resp = client.get("/api/catalog")
    assert resp.status_code == 200
    assert "items" in resp.get_json()

