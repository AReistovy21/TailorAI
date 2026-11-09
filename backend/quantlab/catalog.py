from flask import Blueprint, jsonify

from .auth import roles_required

bp = Blueprint("catalog", __name__, url_prefix="/api/catalog")


@bp.get("")
@roles_required("admin")
def list_catalog():
    # shortcut: no catalog model yet, the endpoint exists to prove the RBAC guard; fill in with the catalog story.
    return jsonify(items=[])
