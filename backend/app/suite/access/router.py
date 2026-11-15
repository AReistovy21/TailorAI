"""HTTP route that issues the Suite CSRF token."""

from flask import Blueprint, Response, jsonify

from app.suite.access.csrf import issue_token, set_anonymous_cookie
from app.suite.access.decorators import public
from app.suite.access.schemas import CsrfTokenRead

blueprint = Blueprint("suite_access", __name__, url_prefix="/api/suite/auth")


@blueprint.get("/csrf")
@public
async def get_csrf_token() -> Response:
    token, anonymous_id = issue_token()
    response = jsonify(CsrfTokenRead(csrf_token=token).model_dump(by_alias=True))
    response.headers["Cache-Control"] = "no-store"
    if anonymous_id is not None:
        set_anonymous_cookie(response, anonymous_id)
    return response
