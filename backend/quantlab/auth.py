import functools
import sqlite3

import click
from flask import Blueprint, g, jsonify, request, session
from flask.cli import with_appcontext
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

# Checked when the email is unknown, so a miss costs as much time as a wrong password.
_DUMMY_HASH = generate_password_hash("dummy-password")


def _public(user):
    return {"id": user["id"], "email": user["email"], "role": user["role"]}


@bp.before_app_request
def load_user():
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        g.user = get_db().execute("SELECT id, email, role FROM users WHERE id = ?", (user_id,)).fetchone()


def roles_required(*roles):
    """401 when not logged in, 403 when the user's role is not in `roles`."""

    def decorator(view):
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return jsonify(error="unauthorized"), 401
            if roles and g.user["role"] not in roles:
                return jsonify(error="forbidden"), 403
            return view(*args, **kwargs)

        return wrapped

    return decorator


@bp.post("/login")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("email"), str) or not isinstance(data.get("password"), str):
        return jsonify(error="email and password are required"), 400
    user = get_db().execute(
        "SELECT id, email, password_hash, role FROM users WHERE email = ?", (data["email"].strip().lower(),)
    ).fetchone()
    password_ok = check_password_hash(user["password_hash"] if user else _DUMMY_HASH, data["password"])
    if user is None or not password_ok:
        return jsonify(error="invalid credentials"), 401
    session.clear()
    session["user_id"] = user["id"]
    return jsonify(user=_public(user))


@bp.get("/me")
@roles_required()
def me():
    return jsonify(user=_public(g.user))


@click.command("create-admin")
@click.option("--email", required=True)
@click.option("--password", required=True)
@with_appcontext
def create_admin(email, password):
    """Create an admin user with a hashed password."""
    email = email.strip().lower()
    if "@" not in email or not password:
        raise click.ClickException("a valid email and a non-empty password are required")
    db = get_db()
    try:
        db.execute(
            "INSERT INTO users (email, password_hash, role) VALUES (?, ?, 'admin')",
            (email, generate_password_hash(password)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        raise click.ClickException(f"a user with email {email} already exists")
    click.echo(f"Created admin {email}")
